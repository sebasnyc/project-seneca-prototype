"""Copy shared by the native windows."""

ADD_CLASS = 'Add a class'
NO_CLASSES = 'Add a class to organize your study.'
NO_TOPICS = 'Choose a class first'
NO_SOURCES = 'No sources in this reply'
STARTUP_UNAVAILABLE = 'Available in the installed version'
KEEP_TOPIC_DRAFT = 'Your draft is ready to send. Empty it or choose another conversation to change topics.'
OPEN_SLOT = 'Add class or study block'
TODAY_DEADLINE = ('deadline', 'deadlines')
TODAY_REVIEW = ('review item', 'review items')

ADD_YOUR_CLASSES = 'Add your classes'
CLASS_NAME = 'Class name'
NO_ASSIGNMENTS_WEEK = 'No assignments due this week.'
NO_REVIEWS = 'No reviews due.'
NO_TOPICS_TODAY = 'No topics to revisit.'
WELCOME_COMPANION = 'Click Seneca to ask a question or hold the microphone button. Right-click for the companion menu.'
STUDY_MATERIAL = 'Class material'


def progress_text(done, total):
    return f'{done} of {total} done' if total else ''
