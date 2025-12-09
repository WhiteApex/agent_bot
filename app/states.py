from aiogram.fsm.state import StatesGroup, State

class Flow(StatesGroup):
    intro_index = State()
    quiz_index = State()
    quiz_errors = State()
    ask_name = State()
    ask_agency = State()
    ask_phone = State()
    ask_birthday = State()
    event_promo = State()
