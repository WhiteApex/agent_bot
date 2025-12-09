from dataclasses import dataclass
from typing import List, Dict, Any, Optional

@dataclass
class IntroMessage:
    text: str
    video_file_id: Optional[str] = None  # file_id видео

@dataclass
class QuizQ:
    text: str
    options: List[str]
    correct_index: int

AgentInfo = Dict[str, Any]