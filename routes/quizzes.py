import json
from typing import Annotated
import bson
from fastapi import APIRouter, Depends, HTTPException, Request, status
from bson import ObjectId
from datetime import datetime as dt

from mongodb import *
from models import *
from utils import random_id, swagger_bearer_scheme

router = APIRouter()

# AUTHORIZED AND ADMIN
@router.post("/quizzes")
def create_quiz(
    quiz: Quiz,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    if not request.state.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied")

    if not quiz.title.strip():
        raise HTTPException(status_code=400, detail="title shouldn't be empty")

    if not all(q_id.strip() for q_id in quiz.question_ids):
        raise HTTPException(status_code=400, detail="there should be no empty question_ids")

    if quiz.difficulty not in ['easy', 'medium', 'hard']:
        raise HTTPException(status_code=400, detail="difficulty must be easy, medium or hard")

    if quiz.time_limit <= 0:
        raise HTTPException(status_code=400, detail="time_limit should be greater than 0")
    
    for i in range(len(quiz.question_ids)):
        try:
            quiz.question_ids[i] = ObjectId(quiz.question_ids[i])

            is_valid_question_id = questions_collection.find_one({ "_id": quiz.question_ids[i] })

            if not is_valid_question_id:
                raise HTTPException(status_code=404, detail=f"question id '{quiz.question_ids[i]}' not found")

        except bson.errors.InvalidId:
            raise HTTPException(status_code=400, detail=f"invalid qustion id {quiz.question_ids[i]}")

    

    new_quiz = {
        "title": quiz.title,
        "description": quiz.description,
        "category": quiz.category,
        "difficulty": quiz.difficulty,
        "question_ids": quiz.question_ids,
        "time_limit": quiz.time_limit,
        "created_at": dt.now()
    }

    quiz_id = quizzes_collection.insert_one(new_quiz).inserted_id
    return {"quiz_id": str(quiz_id)}

# AUTHORIZED
@router.get("/quizzes/get-all-quizzes/{page}")
def get_quizzes(
    page: int,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    if page <= 0:
        raise HTTPException(status_code=400, detail="page should be greater than 0")

    skipping_pages = (page - 1) * 10
    limit = 10

    page_quizzes = quizzes_collection.find({}).skip(skipping_pages).limit(limit)

    quizzes = []
    for quiz in page_quizzes:
        quiz["_id"] = str(quiz["_id"])
        quiz['question_ids'] = [str(question_id) for question_id in quiz['question_ids']]

        quizzes.append(quiz)

    if not quizzes:
        return {"message": "this page is empty"}

    return {"quizzes": quizzes}

# AUTHORIZED
@router.get("/quizzes/{quiz_id}")
def get_quiz(
    quiz_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)
        quiz = quizzes_collection.find_one({ "_id": quiz_id })
        
        if not quiz:
            raise HTTPException(status_code=404, detail="quiz not found")

        quiz['_id'] = str(quiz['_id'])
        quiz["question_ids"] = [str(question_id) for question_id in quiz['question_ids']]

        return quiz

    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")

# AUTHORIZED AND ADMIN
@router.delete("/quizzes/{quiz_id}")
def delete_quiz(
    quiz_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    if not request.state.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied")

    try:
        quiz_id = ObjectId(quiz_id)
        result = quizzes_collection.delete_one({ "_id": quiz_id })

        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="quiz not found")

        return {
            "message": "deleted succesfuly",
            "quiz_id": str(quiz_id)
        }

    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")

# AUTHORIZED
@router.post("/quizzes/{quiz_id}/start")
def start_quiz(
    quiz_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)
        if not quizzes_collection.find_one({ "_id": quiz_id }):
            raise HTTPException(status_code=404, detail="quiz not found")

        _id = random_id()

        with open("quiz.json", 'r') as f:
            quizzes = json.load(f)
            quizzes.append({
                "attempt_id": _id,
                "quiz_id": str(quiz_id),
                "started_at": dt.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            with open('quiz.json', 'w') as f2:
                json.dump(quizzes, f2, indent = 4)

        return {
                "attempt_id": _id,
                "quiz_id": str(quiz_id),
                "started_at": dt.now()
        }
    except bson.errors.InvalidId:
        raise HTTPException(status_code=404, detail="quiz not found")

# AUTHORIZED
@router.post("/quizzes/{quiz_id}/submit")
def submit_quiz(
    quiz_id: str, 
    request: SubmitRequest,
    _request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)
        user_id = ObjectId(request.user_id)
        quiz = quizzes_collection.find_one({ "_id": quiz_id })
        user = users_collection.find_one({ "_id": user_id })

        if not quiz: raise HTTPException(status_code=404, detail="quiz not found")
        if not user: raise HTTPException(status_code=404, detail="user not found")

        seen_q_ids = []

        answers = []

        count = 0
        score = 0
        for answer in request.answers:
            answer['question_id'] = ObjectId(answer['question_id'])

            if 0 > answer['selected_answer'] or 3 < answer['selected_answer']:
                raise HTTPException(status_code=403, detail="only available answers 0, 1, 2 and 3")

            if str(answer['question_id']) in seen_q_ids:
                raise HTTPException(status_code=403, detail="cannot accept duplicate question_ids")

            if answer['question_id'] not in quiz['question_ids']:
                raise HTTPException(status_code=404, detail=f"question not found '{answer['question_id']}'")

            seen_q_ids.append(str(answer['question_id']))

            question = questions_collection.find_one({ "_id": answer['question_id'] })
            if answer['selected_answer'] == question['correct_answer']:
                score += 1
                answers.append({
                                "question_id": answer['question_id'],
                                "selected_answer": answer['selected_answer'],
                                "is_correct": True
                })
            else:
                answers.append({
                    "question_id": answer['question_id'],
                    "selected_answer": answer['selected_answer'],
                    "is_correct": False
                })
            count += 1

        if count != len(quiz['question_ids']):
            raise HTTPException(status_code=400, detail=f"please answer all of the questions (answered {count}/{len(quiz['question_ids'])})")

        with open("quiz.json", "r") as f:
            quizzes = json.load(f)

            for i in quizzes:
                if request.attempt_id == i['attempt_id']:
                    quiz_json = i
                    with open("quiz.json", 'w') as f2:
                        quizzes.remove(i)
                        json.dump(quizzes, f2, indent = 4)
                    break
            else:
                raise HTTPException(status_code=403, detail="quiz didn't started yet or invalid attempt_id")

        started_at = dt.strptime(quiz_json['started_at'], "%Y-%m-%d %H:%M:%S")
        completed_at = dt.now()
        time_taken = completed_at - started_at
        time_taken = int(time_taken.total_seconds())

        total = len(quiz['question_ids'])
        new_result = {
            "user_id": ObjectId(request.user_id),
            "quiz_id": quiz_id,

            "answers": answers,

            "score": score,
            "total_questions": total,
            "percentage": score / total * 100,

            "started_at": started_at,
            "completed_at": completed_at,
            "time_taken": time_taken
        }

        results_collection.insert_one(new_result)
        new_result.pop("_id")
        new_result.pop("user_id")
        new_result.pop("quiz_id")
        new_result.pop("answers")

        return new_result
    except bson.errors.InvalidId:
        raise HTTPException(status_code=404, detail="invalid id")

# AUTHORIZED  
@router.get("/quizzes/{quiz_id}/leaderboard/{page}")
def get_quiz_leaderboard(
    quiz_id: str,
    page: int,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)
        
        if not quizzes_collection.find_one({ "_id": quiz_id }):
            raise HTTPException(status_code=404, detail="Quiz doesnt exist")

        if page <= 0:
            raise HTTPException(status_code=400, detail="page should be greater than 0")

        skipping_value = (page - 1) * 10
        limit = 10

        result = results_collection.aggregate([
            {
                "$match": {
                    "quiz_id": quiz_id
                }
            },
            {
                "$sort": {
                    "score": 1
                }
            },
            {
                "$lookup": {
                    "from":         "users",
                    "localField":   "user_id",
                    "foreignField": "_id",
                    "as":           "user_details"
                }
            },
            {
                "$unwind": {
                    "path": "$user_details"
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "username": "$user_details.username",
                    "score": "$score",
                    "percentage": "$percentage"
                }
            },
            {
                "$group": {
                    "_id": "$username",
                    "score": {
                        "$max": "$score"
                    },
                    "percentage": {
                        "$first": "$percentage"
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
        
        if not final_result and page == 1:
            return {'message': "this quiz haven't been tried yet"}
        elif not final_result and page != 1:
            return {'message': 'this quiz has no statistics on this page'}

        return {'results': final_result}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=403, detail="invalid id")

# AUTHORIZED AND ADMIN
@router.get('/quizzes/{quiz_id}/statistics')
def get_quiz_statistics(
    quiz_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)

        result = results_collection.aggregate([
            {
                "$match": {
                    "quiz_id": quiz_id
                }
            },
            {
                "$group": {
                    "_id": None,
                    "attempts": {
                        "$sum": 1
                    },
                    "average_score": {
                        "$avg": "$score"
                    },
                    "average_percentage": {
                        "$avg": "$percentage"
                    },
                    "highest_score": {
                        "$max": "$score"
                    },
                    "lowest_score": {
                        "$min": "$score"
                    }
                }
            }
        ])

        final_result = list(result)

        if not final_result:
            return {'message': "this quiz haven't been tried yet or invalid id"}

        final_result[0].pop("_id")

        return {"results": final_result}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=403, detail="invalid id")

# AUTHORIZED
@router.get("/quizzes/{quiz_id}/attempts-by-score")
def get_number_of_attempts_by_score(
    quiz_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)

        result = results_collection.aggregate([
            {
                "$match": {
                    "quiz_id": quiz_id
                }
            },
            {
                "$group": {
                    "_id": "$percentage",
                    "attempts": {
                        "$sum": 1
                    }
                }
            },
            {
                "$sort": {
                    "_id": -1
                }
            }
        ])
        
        final_result = list(result)

        if not final_result:
            return {'message': "this quiz haven't been tried yet or invalid id"}

        
        return {"results": final_result}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=403, detail="invalid id")

# AUTHORIZED
@router.get("/quizzes/{quiz_id}/leaderboard-rankings/{page}")
def get_quiz_leaderboard_rankings(
    quiz_id: str,
    page: int,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)

        if not quizzes_collection.find_one({ "_id": quiz_id }):
            raise HTTPException(status_code=404, detail="Quiz doesnt exist")

        if page <= 0:
            raise HTTPException(status_code=400, detail="page should be greater than 0")

        skipping_value = (page - 1) * 10
        limit = 10

        result = results_collection.aggregate([
            {
                "$match": {
                    "quiz_id": quiz_id
                }
            },
            {
                "$lookup": {
                    "from":         "users",
                    "localField":   "user_id",
                    "foreignField": "_id",
                    "as":           "user_details"
                }
            },
            {
                "$unwind": {
                    "path": "$user_details"
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "username": "$user_details.username",
                    "percentage": "$percentage"
                }
            },
            {
                "$group": {
                    "_id": "$username",
                    "percentage": {
                        "$first": "$percentage"
                    }
                }
            },
            {
                "$setWindowFields": {
                    "sortBy": { "percentage": -1 },
                    "output": {
                        "leaderboard_rank": {
                            "$denseRank": {}
                        }
                    }
                }
            },
            {
                "$sort": {
                    "leaderboard_rank": 1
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

        if not final_result and page == 1:
            return {'message': "this quiz haven't been tried yet"}
        elif not final_result and page != 1:
            return {'message': 'this quiz has no statistics on this page'}
        
        return {"results": final_result}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")

# AUTHORIZED
@router.get("/quizzes/{quiz_id}/dashboard")
def get_quiz_dashboard(
    quiz_id: str,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)

        quiz = quizzes_collection.find_one({ "_id": quiz_id })
        if not quiz:
            raise HTTPException(status_code=404, detail="quiz not found")

        result = results_collection.aggregate([
            {
                '$match': {
                    'quiz_id': quiz_id
                }
            },
            {
                '$facet': {
                    'statistics': [
                        {
                            '$lookup': {
                                'from': 'quizzes', 
                                'localField': 'quiz_id', 
                                'foreignField': '_id', 
                                'as': 'quiz'
                            }
                        },
                        {
                            '$unwind': { 'path': '$quiz' }
                        },
                        {
                            '$group': {
                                '_id': None, 
                                'title': {
                                    '$first': '$quiz.title'
                                }, 
                                'attempts': {
                                    '$sum': 1
                                }, 
                                'average_score': {
                                    '$avg': '$score'
                                }, 
                                'average_percentage': {
                                    '$avg': '$percentage'
                                }, 
                                'highest_score': {
                                    '$max': '$score'
                                }
                            }
                        }
                    ],
                    'score_distribution': [
                        {
                            '$bucket': {
                                'groupBy': '$percentage',
                                'boundaries': [ 0, 21, 41, 61, 81, 101 ], 
                                'default': 'Other', 
                                'output': {
                                    'count': {
                                        '$sum': 1
                                    }
                                }
                            }
                        }
                    ], 
                    'leaderboard': [
                        {
                            '$group': {
                                '_id': '$user_id', 
                                'percentage': {
                                    '$max': '$percentage'
                                }
                            }
                        },
                        {
                            '$setWindowFields': {
                                'sortBy': { 'percentage': -1 }, 
                                'output': {
                                    'percentage_rank': {
                                        '$denseRank': {}
                                    }
                                }
                            }
                        },
                        {
                            '$limit': 10
                        },
                        {
                            '$project': {
                                '_id': { '$toString': '$_id' }, 
                                'percentage': '$percentage', 
                                'percentage_rank': '$percentage_rank'
                            }
                        }
                    ],
                    'questions': [
                        {
                            '$lookup': {
                                'from': 'questions', 
                                'localField': 'answers.question_id', 
                                'foreignField': '_id', 
                                'as': 'questions'
                            }
                        },
                        {
                            '$group': {
                                '_id': '$questions.difficulty', 
                                'question_ids': {
                                    '$first': '$answers.question_id'
                                }
                            }
                        }
                    ]
                }
            },
            {
                '$unwind': {
                    'path': '$questions'
                }
            },
            {
                '$project': {
                    'statistics': {
                        '$arrayElemAt': [
                            '$statistics', 0
                        ]
                    },
                    'score_distribution': {
                        '$arrayToObject': {
                            '$map': {
                                'input': '$score_distribution', 
                                'as': 'item', 
                                'in': {
                                    'k': {
                                        '$switch': {
                                            'branches': [
                                                {
                                                    'case': {
                                                        '$eq': [ '$$item._id', 0 ]
                                                    }, 
                                                    'then': '0-20'
                                                },
                                                {
                                                    'case': {
                                                        '$eq': [ '$$item._id', 21 ]
                                                    }, 
                                                    'then': '21-40'
                                                },
                                                {
                                                    'case': {
                                                        '$eq': [ '$$item._id', 41 ]
                                                    }, 
                                                    'then': '41-60'
                                                },
                                                {
                                                    'case': {
                                                        '$eq': [ '$$item._id', 61 ]
                                                    }, 
                                                    'then': '61-80'
                                                },
                                                {
                                                    'case': {
                                                        '$eq': [ '$$item._id', 81 ]
                                                    }, 
                                                    'then': '81-100'
                                                }
                                            ], 
                                            'default': 'Other'
                                        }
                                    }, 
                                    'v': '$$item.count'
                                }
                            }
                        }
                    }, 
                    'top_users': '$leaderboard', 
                    'questions': '$questions'
                }
            },
            {
                '$addFields': {
                    'questions': {
                        '$map': {
                            'input': {
                                '$range': [
                                    0, {
                                        '$size': '$questions.question_ids'
                                    }
                                ]
                            }, 
                            'as': 'idx', 
                            'in': {
                                'question_id': {
                                    '$toString': {
                                        '$arrayElemAt': [
                                            '$questions.question_ids', '$$idx'
                                        ]
                                    }
                                }, 
                                'difficulty': {
                                    '$arrayElemAt': [
                                        '$questions._id', '$$idx'
                                    ]
                                }
                            }
                        }
                    }
                }
            }
        ])

        final_result = list(result)

        if not final_result:
            return {'message': "this quiz haven't been tried yet or invalid id"}

        final_result.insert(0, { "quiz": { "title": quiz["title"] } })

        return {"results": final_result}


    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")

# AUTHORIZED
@router.get("/questions/{quiz_id}/hardest-questions/{page}")
def get_quiz_hardest_questions(
    quiz_id: str,
    page: int,
    request: Request,
    _: Annotated[str, Depends(swagger_bearer_scheme)]
):
    try:
        quiz_id = ObjectId(quiz_id)

        if not quizzes_collection.find_one({ "_id": quiz_id }):
            raise HTTPException(status_code=404, detail="Quiz doesnt exist")

        if page <= 0:
            raise HTTPException(status_code=400, detail="page should be greater than 0")

        skipping_value = (page - 1) * 10
        limit = 10

        result = results_collection.aggregate([
            {
                '$match': {
                    'quiz_id': quiz_id
                }
            },
            {
                '$unwind': {
                    'path': '$answers'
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
                                1,
                                0
                            ]
                        }
                    }
                }
            },
            {
                '$project': {
                    '_id': 0, 
                    'question_id': { "$toString": '$_id' }, 
                    'accuracy': {
                        "$round": [
                            {
                                '$multiply': [
                                    { '$divide': [ '$correct', '$times_answered' ] },
                                    100
                                ] 
                            },
                            2
                        ]
                    }
                }
            },
            {
                '$sort': {
                    'accuracy': 1
                }
            },
            {
                "$skip": skipping_value
            },
            {
                '$limit': limit
            }
        ])

        final_result = list(result)

        if not final_result and page == 1:
            return {'message': "this quiz haven't been tried yet"}
        elif not final_result and page != 1:
            return {'message': 'this quiz has no statistics on this page'}

        return {"result": final_result}

    except bson.errors.InvalidId:
        raise HTTPException(status_code=400, detail="invalid id")