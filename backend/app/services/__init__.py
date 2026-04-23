"""
Google Cloud Speech-to-Text and Text-to-Speech Integration
Supports Hindi and English
"""
import os
from typing import Optional
import io

try:
    from google.cloud import speech_v1, texttospeech_v1
    from google.oauth2 import service_account
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False
    speech_v1 = None
    texttospeech_v1 = None
    service_account = None


class GoogleSpeechService:
    """Google Cloud Speech-to-Text and Text-to-Speech Service"""
    
    def __init__(self):
        """Initialize Google Cloud clients"""
        try:
            creds_path = os.getenv('GOOGLE_APPLICATION_CREDENTIALS', './app/config/google-credentials.json')
            
            if not os.path.exists(creds_path):
                print(f"⚠️  Warning: Google credentials not found at {creds_path}")
                print("STT/TTS will be unavailable. Add credentials to use Google services.")
                self.available = False
                return
            
            credentials = service_account.Credentials.from_service_account_file(creds_path)
            self.speech_client = speech_v1.SpeechClient(credentials=credentials)
            self.tts_client = texttospeech_v1.TextToSpeechClient(credentials=credentials)
            self.available = True
        except Exception as e:
            print(f"⚠️  Google Cloud initialization error: {e}")
            self.available = False
    
    def speech_to_text(
        self, 
        audio_content: bytes, 
        language_code: str = "hi-IN",
        encoding: str = "LINEAR16",
        sample_rate: int = 16000
    ) -> Optional[str]:
        """
        Convert audio to text
        
        Args:
            audio_content: Raw audio bytes
            language_code: Language (hi-IN for Hindi, en-US for English)
            encoding: Audio encoding (LINEAR16, MULAW, OGG_OPUS)
            sample_rate: Sample rate in Hz
        
        Returns:
            Transcribed text or None
        """
        if not self.available:
            return None
        
        try:
            audio = speech_v1.RecognitionAudio(content=audio_content)
            
            encoding_map = {
                "LINEAR16": speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,
                "MULAW": speech_v1.RecognitionConfig.AudioEncoding.MULAW,
                "OGG_OPUS": speech_v1.RecognitionConfig.AudioEncoding.OGG_OPUS,
            }
            
            config = speech_v1.RecognitionConfig(
                encoding=encoding_map.get(encoding, speech_v1.RecognitionConfig.AudioEncoding.LINEAR16),
                sample_rate_hertz=sample_rate,
                language_code=language_code,
                enable_automatic_punctuation=True,
            )
            
            response = self.speech_client.recognize(config=config, audio=audio)
            
            text = ""
            confidence = 0
            for result in response.results:
                if result.alternatives:
                    text += result.alternatives[0].transcript
                    confidence = result.alternatives[0].confidence
            
            return text if text else None
        except Exception as e:
            print(f"STT Error: {e}")
            return None
    
    def text_to_speech(
        self,
        text: str,
        language_code: str = "hi-IN",
        voice_name: Optional[str] = None,
        audio_format: str = "MP3"
    ) -> Optional[bytes]:
        """
        Convert text to speech
        
        Args:
            text: Text to convert
            language_code: Language (hi-IN for Hindi, en-US for English)
            voice_name: Specific voice name (e.g., "hi-IN-Standard-A")
            audio_format: Audio format (MP3, OGG_OPUS, LINEAR16)
        
        Returns:
            Audio bytes or None
        """
        if not self.available:
            return None
        
        try:
            if not voice_name:
                voice_map = {
                    "hi-IN": "hi-IN-Standard-A",
                    "en-US": "en-US-Standard-A",
                }
                voice_name = voice_map.get(language_code, "en-US-Standard-A")
            
            synthesis_input = texttospeech_v1.SynthesisInput(text=text)
            
            voice = texttospeech_v1.VoiceSelectionParams(
                language_code=language_code,
                name=voice_name
            )
            
            audio_config_map = {
                "MP3": texttospeech_v1.AudioConfig.AudioEncoding.MP3,
                "OGG_OPUS": texttospeech_v1.AudioConfig.AudioEncoding.OGG_OPUS,
                "LINEAR16": texttospeech_v1.AudioConfig.AudioEncoding.LINEAR16,
            }
            
            audio_config = texttospeech_v1.AudioConfig(
                audio_encoding=audio_config_map.get(audio_format, texttospeech_v1.AudioConfig.AudioEncoding.MP3),
                pitch=0.0,
                speaking_rate=1.0
            )
            
            response = self.tts_client.synthesize_speech(
                input=synthesis_input,
                voice=voice,
                audio_config=audio_config
            )
            
            return response.audio_content
        except Exception as e:
            print(f"TTS Error: {e}")
            return None


# Fallback STT/TTS using SpeechRecognition + pyttsx3 (offline)
class LocalSpeechService:
    """Fallback local speech service (no internet needed)"""
    
    def __init__(self):
        try:
            import speech_recognition as sr
            import pyttsx3
            self.recognizer = sr.Recognizer()
            self.engine = pyttsx3.init()
            self.available = True
        except ImportError:
            print("⚠️  speech_recognition and/or pyttsx3 not installed")
            print("Install: pip install SpeechRecognition pyttsx3")
            self.available = False
    
    def speech_to_text(self, audio_file_path: str, language: str = "hi-IN") -> Optional[str]:
        """Convert audio file to text (local)"""
        if not self.available:
            return None
        
        try:
            import speech_recognition as sr
            with sr.AudioFile(audio_file_path) as source:
                audio = self.recognizer.record(source)
            text = self.recognizer.recognize_google(audio, language=language)
            return text
        except Exception as e:
            print(f"Local STT Error: {e}")
            return None
    
    def text_to_speech(self, text: str, output_file: str = "/tmp/output.mp3") -> Optional[str]:
        """Convert text to speech (local)"""
        if not self.available:
            return None
        
        try:
            self.engine.say(text)
            self.engine.save_to_file(text, output_file)
            self.engine.runAndWait()
            return output_file if os.path.exists(output_file) else None
        except Exception as e:
            print(f"Local TTS Error: {e}")
            return None


# Export for use
def get_speech_service(prefer_google: bool = True):
    """
    Get appropriate speech service
    
    Args:
        prefer_google: Try Google Cloud first if available
    
    Returns:
        GoogleSpeechService or LocalSpeechService
    """
    if prefer_google:
        google_service = GoogleSpeechService()
        if google_service.available:
            return google_service
    
    return LocalSpeechService()
