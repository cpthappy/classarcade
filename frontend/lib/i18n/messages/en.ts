import type { TranslationKey } from "./de";

export const en: Record<TranslationKey, string> = {
  "meta.description": "Enter a topic, get a game.",
  "meta.playTitle": "Play · Class Arcade",
  "meta.resultsTitle": "Report · Class Arcade",

  "language.de": "German",
  "language.en": "English",
  "language.deNative": "Deutsch",
  "language.enNative": "English",

  "header.languageSwitch": "Language: {current}. Switch to {target}.",
  "header.languageSwitchTitle": "Switch to {target}",
  "header.themeAria": "Appearance: {current}. Switch to {target}.",
  "header.themeTitleToLight": "Switch to light",
  "header.themeTitleToDark": "Switch to dark",
  "header.themeLight": "Light",
  "header.themeDark": "Dark",

  "nav.mainNavigation": "Main navigation",
  "nav.openNavigation": "Open navigation",
  "nav.closeNavigation": "Close navigation",
  "nav.brandLabel": "Class Arcade, home",
  "nav.area": "Section",
  "nav.library": "Library",
  "nav.inPreparation": "{name}, coming soon",
  "nav.inPreparationDescription": "Coming soon.",
  "nav.soon": "Soon",
  "nav.escapeRoom": "Escape Room",
  "nav.myGames": "My games",
  "nav.myGamesDescription": "Games created on this device.",
  "nav.templates": "Templates",
  "nav.templatesDescription": "Ready-made quizzes to use.",

  "pageHead.breadcrumb": "Breadcrumb",

  "modes.quiz.name": "Quiz",
  "modes.quiz.description": "Five questions, all question types.",
  "modes.quiz.detail":
    "A short starter activity. The class plays on their phones and gets instant feedback after every answer.",
  "modes.probeklausuren.name": "Mock exams",
  "modes.probeklausuren.description": "Ten questions, feedback at the end.",
  "modes.probeklausuren.detail":
    "For preparing for a test. More questions in one go, and the report shows where more practice is needed.",
  "modes.hausaufgaben.name": "Homework",
  "modes.hausaufgaben.description": "Three questions, instant feedback.",
  "modes.hausaufgaben.detail":
    "For wrapping up a lesson. Short, with instant feedback on every answer.",

  "home.eyebrow": "For teachers",
  "home.title": "Enter a topic, get a game.",
  "home.lead":
    "Enter a topic and grade level, and in seconds you have a playable quiz for your class. Students join by link or QR code, with no account and no preparation.",
  "home.primary": "Create a new game",
  "home.hint": "First question in under 3 seconds.",
  "home.modesTitle": "Which mode fits your lesson?",
  "home.modesLead":
    "Both modes run on phones and give you a class report afterwards.",

  "create.breadcrumbNewGame": "New game",
  "create.quiz.title": "What should your class play today?",
  "create.quiz.lead": "One topic, one grade level, one mode.",
  "create.exams.title": "Mock exams",
  "create.exams.lead": "For preparing for a test, with feedback at the end.",
  "create.homework.title": "Homework",
  "create.homework.lead": "Short, with instant feedback on every answer.",
  "create.topic.label": "Topic",
  "create.topic.placeholder": "e.g. Photosynthesis",
  "create.grade.label": "Grade level",
  "create.gameLanguage.label": "Game language",
  "create.count.label": "Number of questions",
  "create.difficulty.label": "Difficulty",
  "create.difficulty.easy": "Easy",
  "create.difficulty.medium": "Medium",
  "create.difficulty.hard": "Hard",
  "create.questionTypes.label": "Question types",
  "create.questionTypes.hint":
    "Multiple allowed; they take turns across the questions.",
  "create.compact.label": "Compact mode",
  "create.compact.hint":
    "Short questions and answers, 10 to 15 seconds per question.",
  "create.source.label": "Source (optional)",
  "create.source.placeholder": "https://… or YouTube link",
  "create.materials.label": "Materials (optional)",
  "create.materials.linkLabel": "Link to website or YouTube",
  "create.materials.fileChoose": "Choose a file",
  "create.materials.fileChange": "Choose another file",
  "create.materials.fileHint": "PDF, DOCX, TXT or MD, maximum 5 MB.",
  "create.materials.remove": "Remove",
  "create.materials.filePriority":
    "A file takes priority. The link will be ignored.",
  "create.materials.noMaterial":
    "Without material, the game is generated from the topic alone.",
  "create.preview.eyebrow": "Your game",
  "create.preview.noTopic": "No topic yet",
  "create.preview.questions": "Questions",
  "create.preview.difficulty": "Difficulty",
  "create.preview.questionType": "Question type",
  "create.preview.compact": "Compact mode",
  "create.preview.source": "Source",
  "create.preview.language": "Language",
  "create.preview.none": "None",
  "create.preview.on": "On",
  "create.preview.off": "Off",
  "create.preview.topicOnly": "Topic only",
  "create.preview.website": "Website",
  "create.preview.youtube": "YouTube video",
  "create.submit": "Create game",
  "create.submitting": "Creating…",
  "create.errors.topicTooShort":
    "Enter a topic with at least three characters.",
  "create.errors.noQuestionType": "Choose at least one question type.",
  "create.errors.fileTooLarge": "The file is too large (maximum 5 MB).",
  "create.errors.fallback":
    "Generation is not available right now. Please try again later.",
  "create.errors.sourceUnreadable":
    "The source could not be read. Check the link or file.",
  "create.errors.tooMany":
    "Too many games in a short time. Please try again later.",

  "source.invalidUrl": "Enter a full link, e.g. https://example.org/page.",
  "source.protocol": "Enter a link starting with http or https.",
  "source.noHost": "The link has no host.",

  "notFound.title": "This page does not exist",
  "notFound.lead": "The link may be incomplete, or the game was removed.",
  "notFound.text":
    "Check the address or start again: the home page has all the ways to your games.",
  "notFound.home": "Back to home",
  "notFound.create": "Create a new game",

  "error.title": "Something went wrong",
  "error.lead": "The page could not be loaded. Try again or start over.",
  "error.fallback": "An unexpected error occurred.",
  "error.retry": "Try again",

  "dev.title": "Components",
  "dev.lead":
    "All shared components in their states. Available in development only.",
  "dev.actions": "Actions",
  "dev.createGame": "Create game",
  "dev.cancel": "Cancel",
  "dev.regenerate": "Regenerate",
  "dev.discard": "Discard",
  "dev.disabled": "Disabled",
  "dev.chips": "Chips",
  "dev.input": "Input",
  "dev.topicLabel": "Topic",
  "dev.topicPlaceholder": "e.g. Photosynthesis, Grade 7",
  "dev.answers": "Answers",
  "dev.answerOxygen": "Oxygen",
  "dev.answerCarbonDioxide": "Carbon dioxide",
  "dev.answerNitrogen": "Nitrogen",
  "dev.answerWater": "Water",
  "dev.feedback": "Feedback",
  "dev.feedbackCorrectTitle": "Correct.",
  "dev.feedbackCorrectText":
    "The plant takes in the gas through its stomata.",
  "dev.feedbackWrongTitle": "Not quite.",
  "dev.feedbackWrongText": "The correct answer is carbon dioxide.",
  "dev.progress": "Progress",
  "dev.progressLabel": "Question 3 of 5",
  "dev.questionTypes": "Question types",
  "dev.unknownTypeFallback": "unknown type (fallback)",
  "dev.tiles": "Tiles",
  "dev.tileParticipants": "Participants",
  "dev.tileParticipantsNote": "of 27",
  "dev.tileAverage": "Avg. points",
  "dev.tileAverageNote": "78% correct",
  "dev.tileHardest": "Hardest",
  "dev.tileHardestValue": "Site of photosynthesis",
  "dev.tileHardestNote": "42% correct",

  "results.statusReady": "Completed",
  "results.statusPartial": "Incomplete",
  "results.statusGenerating": "Still running",
  "results.statusFailed": "Failed",
  "results.errorNotFoundTitle": "This report does not exist.",
  "results.errorNotFoundText":
    "The link contains a secret key. It may have been copied incompletely.",
  "results.errorNotFoundHint":
    "Ask the person who created the game for the full link.",
  "results.errorExpiredTitle": "This game is no longer available.",
  "results.errorExpiredText":
    "Reports remain available for seven days after creation. After that, the answers are deleted.",
  "results.errorUnavailableTitle":
    "The report cannot be loaded right now.",
  "results.errorUnavailableText":
    "This may be a network or server issue. Try again in a moment.",
  "results.loadingTitle": "Loading report",
  "results.loadingText": "One moment, we are fetching the answers.",
  "results.retry": "Try again",
  "results.breadcrumb": "Report",
  "results.created": "Created on {date}",
  "results.liveNote":
    "The round is still running. Figures can change with every answer.",
  "results.overview": "Overview",
  "results.participants": "Participants",
  "results.answers_one": "{count} answer",
  "results.answers_other": "{count} answers",
  "results.averagePoints": "Avg. points",
  "results.of": "of {count}",
  "results.noAnswersYet": "no answers yet",
  "results.averageNote": "on average",
  "results.correctTotal": "Correct total",
  "results.percentCorrect": "{percent} correct",
  "results.hardestQuestion": "Hardest question",
  "results.participationTitle": "Participation",
  "results.participationLead":
    "Points and answers per person, sorted by points.",
  "results.noAnswersTitle": "No answers yet",
  "results.noAnswersText":
    "As soon as the class joins in, names and points will appear here.",
  "results.tableCaption":
    "Wrong means answered questions without a correct answer. Without answer means questions the person did not answer.",
  "results.rank": "Rank",
  "results.correctColumn": "Correct",
  "results.incorrectColumn": "Wrong",
  "results.withoutAnswerColumn": "Without answer",
  "results.rateColumn": "Rate",
  "results.perPlayerTitle": "Per person and question",
  "results.perPlayerLead":
    "Correct or wrong per question. C correct, W wrong, – no answer.",
  "results.stateCorrect": "correct",
  "results.stateIncorrect": "wrong",
  "results.stateNoAnswer": "no answer",
  "results.badgeTitle": "Question {ordinal}: {state}",
  "results.badgeQuestion": "Q{ordinal}",
  "results.badgeCorrectShort": "C",
  "results.badgeWrongShort": "W",
  "results.badgeNoAnswerShort": "–",
  "results.givenAnswers": "Given answers",
  "results.questionsTitle": "Questions in detail",
  "results.questionsLead":
    "Per question: the correct answer and how often each answer was chosen.",
  "results.noQuestionsTitle": "No questions yet",
  "results.noQuestionsText":
    "There are no questions for this game yet. They will appear here once generation is complete.",
  "results.noAnswerYet": "no answer yet",
  "results.explanationLabel": "Explanation.",
  "results.noSolution": "No solution",
  "results.answerNumber": "Answer {number}",
  "results.noAnswer": "No answer",
  "results.elementNumber": "Item {number}",
  "results.hotspot": "x {x}, y {y}, radius {radius}",
  "results.hotspotCoords": "x {x}, y {y}",
  "results.correctTag": "correct",
  "results.nobodyAnswered": "Nobody answered this question.",
  "results.optionCountMulti":
    "How often each option was chosen (multiple select)",
  "results.optionCountSingle": "How often each answer was chosen",
  "results.optionCountOrdering":
    "How often each item was in the right position",
  "results.trueFalseCounts": "How often each answer was given",
  "results.clozeCounts": "How often each blank option was chosen",
  "results.barAria": "{correct} correct, {wrong} wrong answered",
  "results.correctLabel": "correct",
  "results.incorrectLabel": "wrong",
  "results.withoutAnswer": "without answer",

  "answer.saved": "Saved",
  "answer.saveChanges": "Save changes",
  "answer.save": "Save answer",

  "common.next": "Next",
  "common.submitAnswer": "Submit",
  "common.correct": "Correct",
  "common.incorrect": "Wrong",
  "common.onePoint": "One point",
  "common.noPoint": "No point",

  "play.gameUnavailable": "This game is no longer available.",
  "play.loadFailed": "We could not load the game.",
  "play.loadFailedConnection":
    "We could not load the game. Check your connection.",
  "play.answerNotReceived":
    "The answer did not arrive. Please try again.",
  "play.typeAgain": "Please try again.",
  "play.reloadForResult":
    "Please reload the page to see your result.",
  "play.connectionTypeAgain":
    "The connection dropped briefly. Please try again.",
  "play.finishFailed":
    "The submission did not work. Please try again.",
  "play.tryAgain": "Please try again.",
  "play.connectionTryAgain":
    "The connection dropped briefly. Please try again.",
  "play.changeSaved": "Change saved.",
  "play.answerSaved": "Answer saved.",
  "play.loadingGame": "Loading game…",
  "play.result": "Result",
  "play.nameTitle": "What is your name?",
  "play.nameLead":
    "Your name will appear in the report later. You do not need anything else.",
  "play.nameLabel": "Your name",
  "play.namePlaceholder": "e.g. Anna",
  "play.start": "Let's go",
  "play.resultLoadFailed":
    "We could not load your result. Check your connection and try again.",
  "play.resultLoading": "Loading result…",
  "play.generationFailedTitle": "The game could not be generated",
  "play.generationFailedLead":
    "There are no questions. Please ask your teacher to create a new game.",
  "play.unsupportedTypeTitle": "This game type is not supported here yet",
  "play.unsupportedTypeLead": "Please ask your teacher to choose a quiz.",
  "play.generatingNotice":
    "The next questions are being generated. You can start with this one.",
  "play.partialNotice":
    "Not all questions could be generated. You can play the ones that are available.",
  "play.playAvailable": "Please play the questions that are already there.",
  "play.metaLine": "{grade} · Question {ordinal} of {expected}",
  "play.progress": "{answered} of {expected} answered",
  "play.back": "Back",
  "play.submitExam": "Submit",
  "play.doneTitle": "All done!",
  "play.doneLead": "You answered {answered} of {expected} questions.",
  "play.doneLeadPartial": " A few questions could not be generated.",
  "play.waitingFirstTitle": "The first question is being generated",
  "play.waitingNextTitle": "The next questions are being generated",
  "play.waitingFirstLead":
    "Your game is ready. The first question will appear here as soon as it is done.",
  "play.waitingNextLead":
    "You have finished the questions so far. As soon as the next one arrives, it will continue here.",
  "play.stalled":
    "This is taking longer than usual. Please let your teacher know.",
  "play.answerOptions": "Answer options",

  "exam.overviewAria": "Question overview",
  "exam.questions": "Questions",
  "exam.statusGenerating": "is still being generated",
  "exam.statusAnswered": "answered",
  "exam.statusOpen": "open",
  "exam.waiting": "waiting",
  "exam.itemAria": "Question {ordinal}, {status}",

  "finish.allAnswered": "All questions are answered.",
  "finish.oneOpen": "One question is still open.",
  "finish.someOpen": "{count} questions are still open.",
  "finish.cannotChange":
    "After submitting, you can no longer change your answers.",
  "finish.title": "Submit?",
  "finish.continueEditing": "Keep editing",
  "finish.submitting": "Submitting…",
  "finish.confirm": "Yes, submit",

  "leaderboard.title": "Leaderboard",
  "leaderboard.loading": "Loading leaderboard…",
  "leaderboard.unavailable":
    "The leaderboard will appear once your teacher ends the game.",
  "leaderboard.gone":
    "The leaderboard is no longer available because the game has expired or no longer exists.",
  "leaderboard.error":
    "The leaderboard could not be loaded. Check your connection and tap Refresh.",
  "leaderboard.empty": "No entries yet.",
  "leaderboard.rank": "Rank",
  "leaderboard.name": "Name",
  "leaderboard.points": "Points",
  "leaderboard.you": "You",
  "leaderboard.refresh": "Refresh",

  "result.yourAnswer": "Your answer",
  "result.correctAnswer": "Correct answer",
  "result.explanation": "Explanation",
  "result.unanswered": "Not answered.",
  "result.clozeItem": "Blank {number}: {value}",

  "feedback.correct": "Correct!",
  "feedback.incorrect": "Not quite right.",
  "feedback.onePointForQuestion": "One point for this question",
  "feedback.noPointForQuestion": "No point for this question",
  "feedback.total": "Total: {score}",
  "feedback.savingAnswer": "Saving answer…",
  "feedback.checkingAnswer": "Checking answer…",

  "question.solution": "Solution:",
  "question.or": " or ",
  "question.singleChoice.hint": "Tap the answer that fits.",
  "question.multiSelect.chooseTwo": "Choose at least two answers.",
  "question.multiSelect.saved": "Your selection is saved.",
  "question.multiSelect.saveHint":
    "Tap Save answer when your selection is ready.",
  "question.multiSelect.submitHint":
    "Tap Submit when your selection is ready.",
  "question.multiSelect.instruction":
    "Multiple answers are possible. Choose at least two.",
  "question.multiSelect.selected": "{count} selected",
  "question.trueFalse.true": "True",
  "question.trueFalse.false": "False",
  "question.trueFalse.groupAria": "Judge the statement",
  "question.trueFalse.correctAnswer": "Correct answer",
  "question.trueFalse.hint": "Decide whether the statement is true.",
  "question.cloze.fallback":
    "This fill-in-the-blank question could not be displayed.",
  "question.cloze.blank": "Blank {number}",
  "question.cloze.saved": "Your answer is saved.",
  "question.cloze.saveHint":
    "Fill in all blanks, then tap Save answer.",
  "question.cloze.submitHint":
    "Fill in all blanks, then tap Submit.",
  "question.anagram.letters": "Letters",
  "question.anagram.lettersAria": "Letters: {letters}",
  "question.anagram.label": "Your solution word",
  "question.anagram.hint": "Up to 60 characters.",
  "question.anagram.feedbackHint":
    "Put the letters in the right order.",
  "question.shortAnswer.label": "Your answer",
  "question.shortAnswer.hint":
    "Up to 60 characters. Capitalisation does not matter.",
  "question.shortAnswer.feedbackHint":
    "Type your answer, then tap Submit.",
  "question.numeric.invalid":
    "Enter a number, e.g. 42 or 3.5.",
  "question.numeric.label": "Your number",
  "question.numeric.hint":
    "A comma or dot is allowed, e.g. 3.5 or 3,5.",
  "question.numeric.feedbackHint":
    "Enter the number, then tap Submit.",
  "question.ordering.instruction":
    "Put the items in the right order using the arrows.",
  "question.ordering.listAria": "Current order",
  "question.ordering.moveUp": "Move {option} up",
  "question.ordering.moveDown": "Move {option} down",
  "question.ordering.submit": "Submit order",
  "question.ordering.correctOrder": "Correct order",
  "question.ordering.feedbackHint":
    "Sort the items from top to bottom.",
  "question.hotspot.fallback":
    "This diagram could not be displayed.",
  "question.hotspot.instruction":
    "Tap a spot on the diagram. You can also use the sliders with the keyboard.",
  "question.hotspot.diagramAlt": "Diagram for the question",
  "question.hotspot.horizontal": "Horizontal",
  "question.hotspot.vertical": "Vertical",
  "question.hotspot.solution":
    "Target area at {x} horizontally and {y} vertically, radius {radius}.",
  "question.hotspot.feedbackHint":
    "Choose a spot on the diagram, then tap Submit.",
  "question.unsupported.notice":
    "This question cannot be displayed here.",
  "question.unsupported.hint":
    "You can skip it and continue with the next question.",

  "myGames.lead": "Games you have created on this device.",
  "myGames.loading": "Loading games…",
  "myGames.emptyTitle": "No games yet",
  "myGames.emptyText":
    "Once you create a game, you will find it here again. The list is stored on this device.",
  "myGames.expired": "Expired",
  "myGames.expiredNote":
    "Games and reports remain available for seven days after creation.",
  "myGames.share": "Share",
  "myGames.shareAria": "Share {title}",
  "myGames.report": "Report",
  "myGames.reportAria": "Report for {title}",
  "myGames.removeGroupAria": "Remove game {title}",
  "myGames.confirmRemove": "Remove this game?",
  "myGames.remove": "Remove",
  "myGames.removeAria": "Remove {title}",
  "myGames.cancel": "Cancel",

  "templates.loadError":
    "Templates cannot be loaded right now. This may be a network or server issue. Try again in a moment.",
  "templates.copyError":
    "The game could not be created. Please try again in a moment.",
  "templates.lead":
    "Ready-made quizzes that are good to go straight away. Pick a template and share it with your class.",
  "templates.loading": "Loading templates…",
  "templates.retry": "Try again",
  "templates.empty": "There are no templates right now.",
  "templates.use": "Use quiz",
  "templates.preparing": "Preparing quiz…",

  "share.forProjector": "For the projector",
  "share.scanTitle": "Scan the QR code",
  "share.scanLead":
    "Scan with a phone camera and your class is straight in the game.",
  "share.qrLabel": "QR code for {url}",
  "share.toShare": "To share",
  "share.linkTitle": "Game link",
  "share.linkLead":
    "The link opens the game on any device. It is meant for the whole class.",
  "share.linkPending": "Preparing link",
  "share.reportTitle": "Report",
  "share.reportLead":
    "This link shows results and answers. Do not show it on the projector or share it with the class.",
  "share.reportMissing":
    "The report link is not stored on this device. Open this page on the device where you created the game.",
  "share.nextTitle": "What happens next",
  "share.nextQr": "Show the QR code",
  "share.nextPlay": "The class plays on phones",
  "share.nextReport": "Open the report",
  "share.qrFailed":
    "The QR code could not be generated. Please use the link next to it.",
  "share.qrPending": "Generating QR code",
  "share.copy": "Copy",
  "share.copied": "Copied",
  "share.copyFailedShare":
    "Copying did not work. Select the link and copy it manually.",
  "share.copyFailedSecret":
    "Copying did not work. Show the link and copy it manually.",
  "share.show": "Show",
  "share.hide": "Hide",
  "share.openNewTab": "Open in new tab",
  "share.linkAria": "Share link",

  "preview.title": "Question preview",
  "preview.lead":
    "Expand to see the quiz and regenerate individual questions.",
  "preview.hideQuestions": "Hide questions",
  "preview.showQuestions": "Show questions",

  "gameShare.notFoundTitle": "This game does not exist",
  "gameShare.notFoundText":
    "The ID in the address does not match any game. Check the link or create a new game.",
  "gameShare.breadcrumbGame": "Game",
  "gameShare.breadcrumbShare": "Share",
  "gameShare.title": "Share",
  "gameShare.lead": "Link and QR code for the class, with questions collapsible.",

  "gamePreview.eyebrow": "Preview",
  "gamePreview.status.generating": "Generating",
  "gamePreview.status.ready": "Ready",
  "gamePreview.status.partial": "Almost ready",
  "gamePreview.status.failed": "Failed",
  "gamePreview.multipleCorrect": "More than one answer is correct.",
  "gamePreview.correct": "Correct",
  "gamePreview.correctOrder": "Correct order",
  "gamePreview.solutionWord": "Solution word",
  "gamePreview.noSolution": "No solution",
  "gamePreview.correctAnswer": "Correct answer",
  "gamePreview.true": "True",
  "gamePreview.false": "False",
  "gamePreview.acceptedAnswers": "Accepted answers",
  "gamePreview.or": " or ",
  "gamePreview.solution": "Solution",
  "gamePreview.targetArea": "Target area",
  "gamePreview.hotspotSolution": "x {x}, y {y}, radius {radius}",
  "gamePreview.clozeSolution": "Fill-in-the-blank text with solution",
  "gamePreview.blank": "Blank {number}",
  "gamePreview.accessInvalid": "Access to this game is no longer valid.",
  "gamePreview.loadFailed": "The preview could not be loaded.",
  "gamePreview.loadFailedConnection":
    "The preview could not be loaded. Check your connection.",
  "gamePreview.regenerateFailed":
    "The question could not be regenerated. Please try again.",
  "gamePreview.connectionLost":
    "The connection dropped briefly. Please try again.",
  "gamePreview.previewOnlyDevice": "Preview only on the creating device",
  "gamePreview.previewOnlyDeviceLead":
    "Access to the game is not stored on this device. Open this page on the device where you created the game.",
  "gamePreview.notAvailable": "No longer available",
  "gamePreview.loading": "Loading preview…",
  "gamePreview.yourGame": "Your game",
  "gamePreview.gradeOpen": "Grade level not set",
  "gamePreview.readyCount_one": "{ready} of {expected} question ready",
  "gamePreview.readyCount_other": "{ready} of {expected} questions ready",
  "gamePreview.generatingNotice":
    "The questions are being generated. This page updates automatically.",
  "gamePreview.partialNotice":
    "Not all questions could be generated. You can regenerate the missing ones.",
  "gamePreview.failedNotice":
    "No questions were generated. Regenerate the questions or create a new game.",
  "gamePreview.stalled": "This is taking longer than usual.",
  "gamePreview.reconnect": "Reconnect",
  "gamePreview.questionNumber": "Question {number}",
  "gamePreview.generatingNow": "Generating…",
  "gamePreview.regenerate": "Regenerate",
  "gamePreview.questionGenerating": "This question is being generated.",
  "gamePreview.questionMissing": "This question is still missing.",
  "gamePreview.regenerating": "Regenerating…",
  "gamePreview.diagramAlt": "Diagram for the question",
  "gamePreview.explanation": "Explanation",

  "imageUpload.tooLarge":
    "The image is too large. Maximum size is 2 MB. Choose a smaller image.",
  "imageUpload.invalidType":
    "We cannot use this file format. Choose a JPEG, PNG or WebP image.",
  "imageUpload.generic": "The image could not be uploaded. Try again.",
  "imageUpload.connection":
    "The connection dropped briefly. The image was not uploaded. Try again.",
  "imageUpload.invalidToken":
    "Access to this game does not match. Open the page on the device where you created the game, or reload it.",
  "imageUpload.notReady":
    "This question is still being generated. Try again in a moment.",
  "imageUpload.questionNotFound":
    "This question no longer exists. Reload the preview.",
  "imageUpload.gameExpired":
    "This game is no longer available. Create a new game.",
  "imageUpload.gameClosed":
    "This game has been closed. The report remains available.",
  "imageUpload.chooseFirst": "Choose an image first.",
  "imageUpload.altRequired":
    "Enter alternative text describing the image.",
  "imageUpload.altTooLong":
    "Alternative text must be 300 characters or fewer. Please shorten it.",
  "imageUpload.saved": "Image saved.",
  "imageUpload.aborted":
    "The upload was cancelled. The image was not uploaded. Try again.",
  "imageUpload.replaceLabel": "Replace image",
  "imageUpload.customLabel": "Custom image",
  "imageUpload.hotspotHint":
    "The image appears in addition to the diagram. Students still tap on the diagram.",
  "imageUpload.chooseAnother": "Choose another file",
  "imageUpload.chooseNew": "Choose new image",
  "imageUpload.choose": "Choose image",
  "imageUpload.hint": "JPEG, PNG or WebP, maximum 2 MB.",
  "imageUpload.altLabel": "Alternative text",
  "imageUpload.altPlaceholder": "e.g. sketch of a leaf",
  "imageUpload.altHint":
    "Describes the image for screen readers. Required, maximum 300 characters.",
  "imageUpload.uploadingProgress": "Uploading image…",
  "imageUpload.uploadingButton": "Uploading…",
  "imageUpload.replaceButton": "Replace image",
  "imageUpload.uploadButton": "Upload image",

  "countPicker.fewer": "One question fewer",
  "countPicker.more": "One question more",
  "common.progress": "Progress",
  "common.questionImageAlt": "Image for this question",
  "common.imageFallback": "Image",
  "common.failedTitle": "Something went wrong",

  "stream.interrupted": "Generation was interrupted.",

  "questionType.single_choice": "Single choice",
  "questionType.multi_select": "Multiple select",
  "questionType.ordering": "Ordering",
  "questionType.anagram": "Anagram",
  "questionType.true_false": "True or false",
  "questionType.cloze": "Fill in the blanks",
  "questionType.short_answer": "Short answer",
  "questionType.numeric": "Number",
  "questionType.hotspot": "Hotspot",

  "common.grade": "Grade {grade}",
  "common.questions_one": "{count} question",
  "common.questions_other": "{count} questions",
  "common.points_one": "{count} point",
  "common.points_other": "{count} points",
};
