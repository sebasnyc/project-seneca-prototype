"""Local note capture and bounded image attachments."""
import base64
from datetime import timedelta
from .brain_core import new_note, has_title
from .school_core import meetings

IMAGE_BYTES = 256 * 1024
IMAGE_DIMENSION = 1600


def capture_subject(data, now, recent):
    subjects = {course['id'] for course in data.get('subjects', [])}
    active = meetings(data, now, now+timedelta(seconds=1))
    linked = next((row['subject'] for row in active if row['start'] <= now < row['end']
                   and row['subject'] in subjects), None)
    ended = sorted(meetings(data, now-timedelta(minutes=60, seconds=1), now),
                   key=lambda row: row['end'], reverse=True)
    last = next((row['subject'] for row in ended if now-timedelta(minutes=60) <= row['end'] <= now
                 and row['subject'] in subjects), None)
    return linked or last or next((identity for identity in recent if identity in subjects), None)


def note_from_capture(data, now, subject, body='', image=None):
    if not body.strip() and image is None:
        raise ValueError('Add text or select a screen region first.')
    title = ('Screen capture' if image else 'Capture') + now.strftime(' · %b %d, %H:%M')
    candidate = title
    index = 2
    while any(note.get('subject') == subject and has_title(note, candidate)
              for note in data.get('brain_notes', [])):
        candidate = f'{title} ({index})'
        index += 1
    note = new_note(data, candidate, body, subject, origin='capture')
    if image:
        note['capture_image'] = image
    return note


def capture_image_bytes(encoded):
    if not isinstance(encoded, str) or len(encoded) > 4*((IMAGE_BYTES+2)//3):
        raise ValueError('Invalid capture attachment size.')
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) > IMAGE_BYTES or not raw.startswith(b'\xff\xd8\xff') or not raw.endswith(b'\xff\xd9'):
        raise ValueError('Invalid capture attachment.')
    return raw
