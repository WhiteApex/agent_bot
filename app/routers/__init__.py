from .start import router as start_router
from .quiz import router as quiz_router
from .profile import router as profile_router
from .admin import router as admin_router
from .errors import router as errors_router
from .event_flow import router as event_flow_router

__all__ = [
    "start_router",
    "quiz_router",
    "profile_router",
    "admin_router",
    "errors_router",
    "event_flow_router",
]
