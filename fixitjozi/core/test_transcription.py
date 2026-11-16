from datetime import timedelta
from io import BytesIO
import wave
from types import SimpleNamespace
from unittest.mock import patch
from unittest import skipUnless
from importlib.util import find_spec

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ServiceGate
from .transcription import TranscriptionUnavailable, transcribe


def wav_recording(seconds=1):
    stream = BytesIO()
    with wave.open(stream, 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b'\x00\x00' * int(16000 * seconds))
    return SimpleUploadedFile('recording.wav',stream.getvalue(),content_type='audio/wav')


class TranscriptionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('transcription-resident')
        self.client.force_login(self.user)

    @patch('core.api.transcribe', return_value={'transcript':'A leaking pipe near the clinic.','language':'en','duration':3,'engine':'local-whisper'})
    def test_authenticated_recording_returns_transcript_without_creating_report(self, engine):
        response = self.client.post(reverse('api_transcription'),{'audio':wav_recording(),'language':'en'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['transcript'],'A leaking pipe near the clinic.')
        self.assertEqual(ServiceGate.objects.count(),1)

    def test_sign_in_and_csrf_are_required(self):
        self.client.logout()
        self.assertEqual(self.client.post(reverse('api_transcription'),{'audio':wav_recording()}).status_code,401)
        secured = Client(enforce_csrf_checks=True)
        secured.force_login(self.user)
        self.assertEqual(secured.post(reverse('api_transcription'),{'audio':wav_recording()}).status_code,403)

    def test_only_one_transcription_can_run_at_a_time(self):
        ServiceGate.objects.create(name='transcription',next_allowed_at=timezone.now()+timedelta(seconds=10))
        response = self.client.post(reverse('api_transcription'),{'audio':wav_recording()})
        self.assertEqual(response.status_code,429)
        self.assertEqual(response['Retry-After'],'5')

    @patch('core.api.transcribe', side_effect=TranscriptionUnavailable('Transcription unavailable. Type your transcript.'))
    def test_model_failure_has_a_recoverable_response(self, engine):
        response = self.client.post(reverse('api_transcription'),{'audio':wav_recording()})
        self.assertEqual(response.status_code,503)
        self.assertIn('transcript',response.json()['error']['message'])

    @patch('core.api.transcribe', return_value={'transcript':''})
    def test_silence_does_not_claim_a_successful_transcript(self, engine):
        response = self.client.post(reverse('api_transcription'),{'audio':wav_recording()})
        self.assertEqual(response.status_code,422)

    @patch('core.transcription.model')
    @skipUnless(find_spec('av') and find_spec('numpy'), 'Install requirements-transcription.txt for audio decoder checks')
    def test_decoder_rejects_invalid_and_overlong_audio_before_inference(self, factory):
        for audio in [SimpleUploadedFile('bad.wav',b'not audio'),wav_recording(122)]:
            with self.assertRaises(ValueError):
                transcribe(audio)
        factory.return_value.transcribe.assert_not_called()

    @patch('core.transcription.model')
    @skipUnless(find_spec('av') and find_spec('numpy'), 'Install requirements-transcription.txt for audio decoder checks')
    def test_bounded_decoder_passes_audio_to_the_local_model(self, factory):
        engine = factory.return_value
        engine.supported_languages = ['en']
        engine.transcribe.return_value = ([SimpleNamespace(text='A pipe is leaking.')],SimpleNamespace(language='en'))
        self.assertEqual(transcribe(wav_recording(),'en')['transcript'],'A pipe is leaking.')
