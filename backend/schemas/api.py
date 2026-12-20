"""HTTP-Modelle für den Vertrag in ``docs/api.md``.

Requests sind strikt (``extra="forbid"``); Responses beschreiben, was das Backend
liefert. Die Spiel-Sicht kommt aus :mod:`schemas.game` — hier stehen nur Hülle,
Antworten und Auswertung.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from schemas.game import (
    EscapeMode,
    EscapeRoom,
    FeedbackMode,
    GameType,
    HotspotArea,
    LanguageCode,
    MatchPair,
    Passage,
    PublicEscapeRoomGame,
    PublicMatchPairsGame,
    PublicQuizRaceGame,
    QuestionType,
    QuizQuestion,
    Skill,
    is_finite_number,
)


class _ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Difficulty = Literal["easy", "medium", "hard"]


class SourceInput(_ApiModel):
    type: Literal["url", "youtube"]
    url: str = Field(min_length=8, max_length=2048)


class GameCreate(_ApiModel):
    type: GameType = Field(
        default="quiz_race",
        description="quiz_race oder match_pairs (Zuordnungsspiel)",
    )
    topic: str = Field(min_length=3, max_length=200)
    grade_level: str = Field(min_length=1, max_length=50)
    question_count: int = Field(default=5, ge=1, le=24)
    content_language: LanguageCode
    ui_language: LanguageCode
    difficulty: Difficulty = "medium"
    compact: bool = Field(
        default=False,
        description="Kurzmodus: kurze Fragen/Optionen/Erklärungen, knappes Zeitlimit",
    )
    stimulus: bool = Field(
        default=False,
        description=(
            "Gemeinsame Passage: erzeugt eine Passage (oder nutzt das Quellmaterial) "
            "und verweist alle Fragen darauf"
        ),
    )
    feedback: FeedbackMode = Field(
        default="immediate",
        description="immediate: Rückmeldung nach jeder Antwort; end: erst nach Abgabe",
    )
    time_limit_seconds: int = Field(
        default=20,
        ge=5,
        le=120,
        description="Zeitlimit pro Frage in Sekunden; Vorgabe für den Prompt",
    )
    mode: EscapeMode = Field(
        default="solo",
        description="Nur escape_room: solo oder team (Gruppenmodus)",
    )
    team_size: int | None = Field(
        default=None,
        ge=2,
        le=3,
        description="Nur escape_room im Gruppenmodus: 2 oder 3 Sitze",
    )
    room_count: int = Field(
        default=3,
        ge=3,
        le=6,
        description="Nur escape_room: Anzahl der Räume, 3 bis 6",
    )
    source: SourceInput | None = None
    question_types: list[QuestionType] = Field(
        default_factory=lambda: ["single_choice"],
        min_length=1,
        max_length=9,
        description="Erlaubte Fragetypen; werden reihum auf die Fragen verteilt",
    )

    @field_validator("question_types")
    @classmethod
    def question_types_unique(cls, values: list[str]) -> list[str]:
        if len(set(values)) != len(values):
            raise ValueError("question_types dürfen sich nicht wiederholen")
        return values

    @model_validator(mode="after")
    def match_pairs_count_valid(self) -> GameCreate:
        if self.type == "match_pairs" and not 3 <= self.question_count <= 6:
            raise ValueError("match_pairs braucht 3 bis 6 Paare (question_count)")
        if self.type == "match_pairs" and self.stimulus:
            raise ValueError("match_pairs unterstützt keinen stimulus")
        if self.type != "escape_room":
            if self.mode != "solo" or self.team_size is not None:
                raise ValueError("mode und team_size gehören nur zu escape_room")
            if self.room_count != 3:
                raise ValueError("room_count gehört nur zu escape_room")
            if self.question_count > 10:
                raise ValueError("question_count darf höchstens 10 sein")
        elif self.mode == "team":
            if self.team_size is None:
                raise ValueError("escape_room team braucht team_size 2 oder 3")
            if self.stimulus:
                raise ValueError("escape_room unterstützt keinen stimulus")
        else:
            if self.team_size is not None:
                raise ValueError("team_size gehört nur zum Gruppenmodus")
            if (
                self.question_count % self.room_count != 0
                or not 2 <= self.question_count // self.room_count <= 4
            ):
                raise ValueError(
                    "escape_room solo braucht 2 bis 4 Fragen je Raum "
                    "(question_count = 2, 3 oder 4 mal room_count)"
                )
            if self.stimulus:
                raise ValueError("escape_room unterstützt keinen stimulus")
        return self


class GameCreated(_ApiModel):
    game_id: UUID
    type: str = "quiz_race"
    # "ready" bei einer Kopie aus einer Vorlage, sonst "generating".
    status: Literal["generating", "ready"]
    result_token: str
    expected_question_count: int
    difficulty: Difficulty = "medium"
    compact: bool = False
    stimulus: bool = False
    feedback: FeedbackMode = "immediate"
    time_limit_seconds: int = 20
    created_at: datetime
    expires_at: datetime


class TemplateSummary(_ApiModel):
    id: str
    title: str
    topic: str
    grade_level: str
    content_language: LanguageCode
    question_count: int
    description: str


class TemplateListResponse(_ApiModel):
    templates: list[TemplateSummary]


class PlaySnapshot(_ApiModel):
    status: str
    expected_question_count: int
    stimulus: bool = False
    feedback: FeedbackMode = "immediate"
    time_limit_seconds: int = 20
    created_at: datetime
    expires_at: datetime
    game: PublicQuizRaceGame | PublicMatchPairsGame | PublicEscapeRoomGame | None


class GameView(_ApiModel):
    """Vollansicht. Bewusst ohne die Lückenlosigkeit von ``QuizRaceGame``.

    Während ``generating`` oder ``partial`` fehlen Fragen; die Ordinalzahlen
    sagen welche. Ist das Spiel vollständig, entspricht die Form ``game.v1``.
    """

    schema_version: int
    game_id: UUID
    type: str
    title: str
    topic: str
    content_language: str
    ui_language: str
    grade_level: str
    feedback: FeedbackMode = "immediate"
    passages: list[Passage] = Field(default_factory=list)
    questions: list[QuizQuestion] = Field(default_factory=list)
    pairs: list[MatchPair] = Field(default_factory=list)
    extra_right: list[str] = Field(default_factory=list)
    mode: EscapeMode | None = None
    team_size: int | None = None
    rooms: list[EscapeRoom] = Field(default_factory=list)
    time_limit_seconds: int = 20


class FullGameView(_ApiModel):
    status: str
    expected_question_count: int
    expected_room_count: int | None = None
    stimulus: bool = False
    feedback: FeedbackMode = "immediate"
    time_limit_seconds: int = 20
    missing_ordinals: list[int]
    created_at: datetime
    expires_at: datetime
    game: GameView | None


class GivenIndex(_ApiModel):
    index: int = Field(ge=0)


class GivenIndices(_ApiModel):
    indices: list[Annotated[int, Field(ge=0)]] = Field(min_length=2, max_length=6)


class GivenOrder(_ApiModel):
    order: list[Annotated[int, Field(ge=0)]] = Field(min_length=2, max_length=6)


class GivenText(_ApiModel):
    text: str = Field(min_length=1, max_length=60)


class GivenValue(_ApiModel):
    value: bool


class GivenNumber(_ApiModel):
    value: int | float

    @field_validator("value", mode="before")
    @classmethod
    def value_is_finite_number(cls, value: object) -> object:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("value muss eine Zahl sein")
        if not is_finite_number(value):
            raise ValueError("value muss eine endliche Zahl sein")
        return value


class GivenBlanks(_ApiModel):
    blanks: list[Annotated[int, Field(ge=0)]] = Field(min_length=1, max_length=4)


class GivenRight(_ApiModel):
    right_id: str = Field(pattern=r"^r[1-9]\d*$", max_length=10)


class GivenPoint(_ApiModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)

    @field_validator("x", "y", mode="before")
    @classmethod
    def coordinate_is_finite_number(cls, value: object) -> object:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Koordinate muss eine Zahl sein")
        if not is_finite_number(value):
            raise ValueError("Koordinate muss endlich sein")
        return value


GivenAnswer = (
    GivenIndex
    | GivenIndices
    | GivenOrder
    | GivenText
    | GivenValue
    | GivenNumber
    | GivenBlanks
    | GivenRight
    | GivenPoint
)


class AnswerSubmit(_ApiModel):
    game_id: UUID
    player_id: UUID
    player_name: str = Field(min_length=1, max_length=40)
    state_token: str | None = Field(default=None, max_length=128)
    item_ref: str = Field(
        pattern=r"^(?:[qp][1-9][0-9]*|r[1-9]_(?:puzzle|q[1-9][0-9]*))$",
        max_length=10,
    )
    given: GivenAnswer


class EscapeTeamMember(_ApiModel):
    seat: str
    player_name: str | None = None
    occupied: bool = False
    solved_count: int = 0
    current_room: str | None = None


class EscapeState(_ApiModel):
    """Zustand einer Person im Escape Room — inklusive Teamstatus, ohne fremde Inhalte."""

    game_id: UUID
    player_id: UUID
    state_token: str | None = None
    mode: EscapeMode = "solo"
    seat: str | None = None
    team_id: UUID | None = None
    team_code: str | None = None
    team_size: int | None = None
    current_room: str = "r1"
    score: int = 0
    unlocked_rooms: list[str] = Field(default_factory=lambda: ["r1"])
    solved_items: list[str] = Field(default_factory=list)
    released_seats: list[str] = Field(default_factory=list)
    inventory: list[str] = Field(default_factory=list)
    attempts: dict[str, int] = Field(default_factory=dict)
    door_attempts: int = 0
    room_ready: bool = False
    finished: bool = False
    members: list[EscapeTeamMember] = Field(default_factory=list)
    game: PublicEscapeRoomGame | None = None


class TeamCreate(_ApiModel):
    player_id: UUID
    player_name: str = Field(min_length=1, max_length=40)
    state_token: str | None = Field(default=None, max_length=128)


class TeamJoin(_ApiModel):
    player_id: UUID
    player_name: str = Field(min_length=1, max_length=40)
    state_token: str | None = Field(default=None, max_length=128)
    code: str = Field(min_length=6, max_length=6, pattern=r"^[A-Za-z0-9]{6}$")


class TeamView(_ApiModel):
    game_id: UUID
    team_id: UUID
    code: str
    seat: str
    team_size: int
    state: EscapeState


class ReleaseSeat(_ApiModel):
    player_id: UUID
    state_token: str | None = Field(default=None, max_length=128)
    seat: str = Field(pattern=r"^[ABC]$")


class AnswerFeedback(_ApiModel):
    correct: bool
    correct_index: int | None = None
    correct_indices: list[int] | None = None
    correct_order: list[int] | None = None
    solution: str | None = None
    correct_value: bool | int | float | None = None
    accepted_answers: list[str] | None = None
    tolerance: float | None = None
    correct_blanks: list[int] | None = None
    blank_results: list[bool] | None = None
    correct_right_id: str | None = None
    correct_hotspot: HotspotArea | None = None
    explanation: str
    points: int
    total_score: int
    door_opened: bool = False
    item_gained: str | None = None
    room_ready: bool = False
    finished: bool = False
    state: EscapeState | None = None


class AnswerAck(_ApiModel):
    """Schlanke Antwort im Modus ``feedback="end"`` — ohne jede Lösung."""

    accepted: bool = True
    item_ref: str
    answered: int


class FinishRequest(_ApiModel):
    player_id: UUID
    player_name: str = Field(min_length=1, max_length=40)


class FinishAnswer(AnswerFeedback):
    """Bewertung einer Frage im Abschlussergebnis."""

    item_ref: str
    ordinal: int
    given: dict


class FinishResult(_ApiModel):
    game_id: UUID
    player_id: UUID
    player_name: str
    finished_at: datetime
    answered: int
    expected_question_count: int
    total_score: int
    answers: list[FinishAnswer] = Field(default_factory=list)


class LeaderboardEntry(_ApiModel):
    rank: int
    player_id: UUID
    player_name: str
    score: int
    answered: int


class LeaderboardView(_ApiModel):
    game_id: UUID
    type: str = "quiz_race"
    title: str
    status: str
    closed_at: datetime | None = None
    players: list[LeaderboardEntry] = Field(default_factory=list)


class RegenerateResponse(_ApiModel):
    ordinal: int
    status: Literal["generating"]


class CloseResponse(_ApiModel):
    game_id: UUID
    status: Literal["closed"]
    closed_at: datetime


class QuestionImageResponse(_ApiModel):
    game_id: UUID
    ordinal: int
    image_url: str
    content_type: str
    size_bytes: int
    alt_text: str | None = None


class ResultGame(_ApiModel):
    game_id: UUID
    type: str = "quiz_race"
    title: str
    topic: str
    grade_level: str
    content_language: str
    ui_language: str
    difficulty: Difficulty = "medium"
    compact: bool = False
    stimulus: bool = False
    feedback: FeedbackMode = "immediate"
    time_limit_seconds: int = 20
    mode: str | None = None
    team_size: int | None = None
    status: str
    closed_at: datetime | None = None
    created_at: datetime
    expires_at: datetime


class PlayerAnswer(_ApiModel):
    """Eine gegebene Antwort, aus Sicht der Auswertung."""

    ordinal: int
    pair_id: str | None = None
    given_index: int | None = None
    given_indices: list[int] | None = None
    given_order: list[int] | None = None
    given_text: str | None = None
    given_value: bool | None = None
    given_number: float | None = None
    given_blanks: list[int] | None = None
    given_right_id: str | None = None
    given_x: float | None = None
    given_y: float | None = None
    attempts: int = 1
    correct: bool
    points: int


class ResultPlayer(_ApiModel):
    player_id: UUID
    player_name: str
    answered: int
    correct: int
    score: int
    finished: bool = False
    finished_at: datetime | None = None
    answers: list[PlayerAnswer] = Field(default_factory=list)
    # escape_room: Sitz, Team und Fortschritt
    seat: str | None = None
    team_code: str | None = None
    current_room: str | None = None
    inventory: list[str] = Field(default_factory=list)


class ResultQuestion(_ApiModel):
    ordinal: int
    type: QuestionType = "single_choice"
    skill: Skill = "understand"
    passage_id: str | None = None
    prompt: str
    options: list[str] = Field(default_factory=list)
    correct_index: int | None = None
    correct_indices: list[int] | None = None
    correct_order: list[int] | None = None
    solution: str | None = None
    text: str | None = None
    blanks: list[list[str]] | None = None
    correct_value: bool | int | float | None = None
    accepted_answers: list[str] | None = None
    tolerance: float | None = None
    correct_blanks: list[int] | None = None
    blank_counts: list[list[int]] | None = None
    hotspot: HotspotArea | None = None
    explanation: str
    format: Literal["plain", "markdown"] = "markdown"
    answered: int
    correct: int
    correct_rate: float | None
    # Wie oft welche Antwortmöglichkeit gewählt wurde, Index wie in ``options``.
    # Bei multi_select zählt jede gewählte Option einzeln; bei ordering, wie oft
    # die Option an der richtigen Position stand.
    given_counts: list[int] = Field(default_factory=list)


class SkillSummary(_ApiModel):
    skill: Skill
    questions: int
    answered: int
    correct: int
    correct_rate: float | None


class PassageSummary(_ApiModel):
    id: str
    title: str | None = None
    questions: int
    answered: int
    correct: int
    correct_rate: float | None


class ResultPair(_ApiModel):
    id: str
    left: str
    right: str
    rights: list[str] = Field(default_factory=list)
    answered: int
    correct: int
    correct_rate: float | None
    attempts: int = 0
    given_counts: list[int] = Field(default_factory=list)


class ResultEscapeMember(_ApiModel):
    seat: str
    player_id: UUID | None = None
    player_name: str | None = None
    occupied: bool = False
    solved: int = 0
    score: int = 0


class ResultEscapeTeam(_ApiModel):
    team_id: UUID
    code: str
    current_room: str
    unlocked_rooms: list[str] = Field(default_factory=list)
    solved_items: list[str] = Field(default_factory=list)
    released_seats: list[str] = Field(default_factory=list)
    inventory: list[str] = Field(default_factory=list)
    door_attempts: int = 0
    finished: bool = False
    members: list[ResultEscapeMember] = Field(default_factory=list)


class ResultEscapeQuestion(_ApiModel):
    item_ref: str
    question: ResultQuestion


class ResultEscapeClueSet(_ApiModel):
    seat: str
    lines: list[str] = Field(default_factory=list)


class ResultEscapePuzzle(_ApiModel):
    kind: str = "code"
    prompt: str
    answer: str
    explanation: str
    clues: list[ResultEscapeClueSet] = Field(default_factory=list)
    solved: int = 0


class ResultEscapeRoom(_ApiModel):
    id: str
    ordinal: int
    name: str
    intro: str
    door_label: str
    item_id: str
    item_name: str
    item_description: str
    questions: list[ResultEscapeQuestion] = Field(default_factory=list)
    puzzle: ResultEscapePuzzle | None = None


class ResultsView(_ApiModel):
    game: ResultGame
    players: list[ResultPlayer]
    questions: list[ResultQuestion]
    skills: list[SkillSummary] = Field(default_factory=list)
    passages: list[PassageSummary] = Field(default_factory=list)
    pairs: list[ResultPair] = Field(default_factory=list)
    escape_rooms: list[ResultEscapeRoom] = Field(default_factory=list)
    escape_teams: list[ResultEscapeTeam] = Field(default_factory=list)


class ErrorBody(_ApiModel):
    code: str
    message: str
    details: list[dict] | None = None


class ErrorEnvelope(_ApiModel):
    error: ErrorBody
