from typing import Annotated

import bson
from fastapi import APIRouter, Depends, HTTPException, Request, status
from datetime import datetime as dt
from bson import ObjectId

from models import UserRequest
from mongodb import *
from auth.utils.auth_utils import get_password_hash
from utils import swagger_bearer_scheme

router = APIRouter()

# NO AUTH
@router.post("/users")
def create_user(user: UserRequest):
    unique_email = users_collection.find_one({ "email": user.email })
    if unique_email:
        raise HTTPException(status_code=status.HTTP_226_IM_USED, detail="email is not unique")

    if not user.username.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="username shouldn't be empty")
    if not user.email.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="email shouldn't be empty")
    if not user.password.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="password shouldn't be empty")

    if "admin" not in [i['role'] for i in users_collection.find({})]:
        new_user = {
            "username": user.username,
            "email": user.email,
            "password_hash": get_password_hash(user.password),
            "created_at": dt.now(),
            "role": "admin"
        }
    else:
        new_user = {
            "username": user.username,
            "email": user.email,
            "password_hash": get_password_hash(user.password),
            "created_at": dt.now(),
            "role": "user"
        }

    user_id = users_collection.insert_one(new_user).inserted_id
    return {"user_id": str(user_id)}

# AUTHORIZED
@router.get("/users/{user_id}")
def get_user(
    user_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        user_id = ObjectId(user_id)
        user = users_collection.find_one({ "_id": user_id })

        if not user:
            raise HTTPException( status_code=404, detail="user not found")

        user['_id'] = str(user['_id'])
        user.pop("password_hash")

        return user
    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")

# AUTHORIZED
@router.get("/users/{user_id}/statistics")
def get_user_statistics(
    user_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        user_id = ObjectId(user_id)

        result = results_collection.aggregate([
                {
                    '$match': {
                        'user_id': user_id
                    }
                }, {
                    '$group': {
                        '_id': None, 
                        'quizzes_taken': {
                            '$sum': 1
                        }, 
                        'average_score': {
                            '$avg': '$score'
                        }, 
                        'best_score': {
                            '$max': '$score'
                        }, 
                        'total_questions_answered': {
                            '$sum': {
                                '$size': '$answers'
                            }
                        }, 
                        'correct_answers': {
                            '$sum': '$score'
                        }
                    }
                },
                {
                    '$project': {
                        '_id': 0, 
                        'quizzes_taken': '$quizzes_taken', 
                        'average_score': '$average_score', 
                        'best_score': '$best_score', 
                        'total_questions_answered': '$total_questions_answered', 
                        'correct_answers': '$correct_answers', 
                        'accuracy': {
                            '$multiply': [
                                {
                                    '$divide': [
                                        '$correct_answers', '$total_questions_answered'
                                    ]
                                }, 100
                            ]
                        }
                    }
                }
            ])

        final_result = list(result)

        if not final_result:
            return {"message": "this user has no statistics or invalid id"}

        return {"result": final_result}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")

# AUTHORIZED
@router.get("/users/{user_id}/history/{page}")
def get_user_history(
    user_id: str,
    page: int,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        user_id = ObjectId(user_id)

        user_exists = users_collection.find_one({ "_id": user_id })
        if not user_exists:
            raise HTTPException(status_code=404, detail="user does not exist")

        if page <= 0:
            raise HTTPException(status_code=400, detail="page should be greater than 0")

        # page 1 => 0 - 10 docs
        # page 2 => 10 - 20 docs
        # ...
        skipping_value = (page - 1) * 10
        limit = 10

        result = results_collection.aggregate([
            {
                "$match": {
                    "user_id": user_id
                }
            },
            {
                "$lookup": {
                    "from":         "quizzes",
                    "localField":   "quiz_id",
                    "foreignField": "_id",
                    "as":           "quiz"
                }
            },
            {
                "$unwind": {
                    "path": "$quiz"
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "title": "$quiz.title",
                    "percentage": "$percentage",
                    "quiz_started_at": "$started_at"
                }
            },
            {
                "$group": {
                    "_id": "$title",
                    "average_percentage": {
                        "$avg": "$percentage"
                    },
                    "started_at": {
                        "$first": "$quiz_started_at"
                    }
                }
            },
            {
                "$skip": skipping_value
            },
            {
                "$limit": limit
            }
        ])

        final_result = list(result)

        if not final_result:
            return {"message": "this user has no statistics on this page"}

        return {"result": final_result}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")