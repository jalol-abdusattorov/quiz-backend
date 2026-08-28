from fastapi import APIRouter, Depends, HTTPException, Request, status
import bson
from bson.objectid import ObjectId
from typing import Annotated

from models import QuestionRequest
from mongodb import *
from utils import swagger_bearer_scheme

router = APIRouter()

# AUTHORIZED AND ADMIN
@router.post("/questions")
def create_question(
    question: QuestionRequest,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    if not request.state.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied")
    
    if not question.question.strip():
        raise HTTPException(status_code=400, detail="question must not be empty")
    
    if len(question.options) != 4:
        raise HTTPException(status_code=400, detail="only 4 options")
    
    if question.correct_answer < 0 or question.correct_answer > 3:
        raise HTTPException(status_code=400, detail="correct answer must be 0, 1, 2 or 3")

    if question.difficulty not in ['easy', 'medium', 'hard']:
        raise HTTPException(status_code=400, detail="difficulty must be easy, medium or hard")

    seen = []

    for i in question.options:
        if i not in seen:
            seen.append(i)
        else:
            raise HTTPException(status_code=400, detail="cannot accept duplicate options")

    new_question = {
        "question": question.question,
        "options": question.options,
        "correct_answer": question.correct_answer,
        "category": question.category,
        "difficulty": question.difficulty
    }

    question_id = questions_collection.insert_one(new_question).inserted_id
    return {"question_id": str(question_id)}

# AUTHORIZED AND ADMIN
@router.get("/questions/{question_id}")
def get_question(
    question_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    if not request.state.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied")

    try:
        question_id = ObjectId(question_id)
        question = questions_collection.find_one({ "_id": question_id }, { "_id": 1, "question": 1, "options": 1, "category": 1, "difficulty": 1})

        if not question:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="question not found")

        question['_id'] = str(question['_id'])

        return question

    except bson.errors.InvalidId:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="invalid id")

# AUTHORIZED AND ADMIN
@router.get("/questions/{question_id}/statistics")
def get_question_statistics(
    question_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    if not request.state.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied")

    try:
        question_id = ObjectId(question_id)

        result = results_collection.aggregate([
            {
                '$unwind': {
                    'path': '$answers'
                }
            },
            {
                '$match': {
                    'answers.question_id': question_id
                }
            },
            {
                '$group': {
                    '_id': '$answers.question_id', 
                    'times_answered': {
                        '$sum': 1
                    }, 
                    'correct': {
                        '$sum': {
                            '$cond': [
                                { '$eq': [ '$answers.is_correct', True ] },
                                1, # if answer is correct
                                0  # if answer is not correct
                            ]
                        }
                    }
                }
            },
            {
                '$project': {
                    '_id': 0,
                    'question_id': '$_id',
                    'times_answered': '$times_answered',
                    'correct': '$correct',
                    'incorrect': {
                        '$subtract': [ '$times_answered', '$correct' ]
                    },
                    'accuracy': {
                        '$multiply': [
                            { '$divide': [ '$correct', '$times_answered' ] },
                            100
                        ]
                    }
                }
            }
        ])

        final_result = list(result)
        
        if not final_result:
            return {"message": "this user has no statistics or invalid id"}

        final_result[0]["question_id"] = str(final_result[0]["question_id"])
        final_result[0]['accuracy'] = round(final_result[0]['accuracy'], 2)

        return {"result": final_result[0]}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")