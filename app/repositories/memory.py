from typing import Dict, Set
from ..models import AgentInfo

class MemoryRepo:
    """
    Простейшее «хранилище» в памяти процесса.
    Для отказоустойчивости замените на SQLite/Redis/Sheets.
    """
    def __init__(self) -> None:
        self.passed_user_ids: Set[int] = set()
        self.agents_info: Dict[int, AgentInfo] = {}

    # Passed
    def mark_passed(self, user_id: int) -> None:
        self.passed_user_ids.add(user_id)

    def all_passed(self) -> Set[int]:
        return set(self.passed_user_ids)

    # Agents
    def save_agent(self, user_id: int, info: AgentInfo) -> None:
        self.agents_info[user_id] = info

    def agents_count(self) -> int:
        return len(self.agents_info)

repo = MemoryRepo()
