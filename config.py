from dataclasses import dataclass, field
from typing import List


@dataclass
class AppConfig:
    refresh_interval_ms: int = 300
    max_messages: int = 500
    tts_enabled: bool = True
    tts_speed: int = 0      # SAPI Rate: -10 to 10
    tts_volume: int = 80    # SAPI Volume: 0 to 100
    highlight_keywords: List[str] = field(default_factory=lambda: [
        "进球", "红牌", "黄牌", "点球", "得分", "射门", "绝杀", "危险进攻"
    ])
