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
