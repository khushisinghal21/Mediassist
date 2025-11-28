from typing import Dict, List


class FamilyConnectAgent:
    def __init__(self) -> None:
        self._updates: Dict[str, List[str]] = {}

    def queue_update(self, user_id: str, message: str) -> None:
        print(f"[FAMILY] Update for {user_id}: {message}")
        self._updates.setdefault(user_id, []).append(message)

    def list_updates(self, user_id: str) -> List[str]:
        return list(self._updates.get(user_id, []))


