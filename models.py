from pydantic import BaseModel

class UserRequest(BaseModel):
    username: str
    email: str = "user@example.com"
    password: str

class Quiz(BaseModel):
    title: str
    description: str
    category: str
    difficulty: str
    question_ids: list[str]
    time_limit: int

class QuestionRequest(BaseModel):
    question: str
    options: list[str]
    correct_answer: int
    category: str
    difficulty: str

class SubmitRequest(BaseModel):
    user_id: str
    attempt_id: int
    answers: list[dict] = [{"question_id": "...", "selected_answer": 0}]