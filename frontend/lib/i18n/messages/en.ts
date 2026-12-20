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
