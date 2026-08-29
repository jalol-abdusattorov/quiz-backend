# 11. Suggested project progression

I would give him the project in these stages rather than all requirements at once:

### Phase 1 — CRUD

* [✅] Create users
* [✅] Create questions
* [✅] Create quizzes
* [✅] Retrieve quizzes
* [✅] Store everything in MongoDB

### Phase 2 — Quiz engine

* [✅] Start quiz
* [✅] Submit answers
* [✅] Validate submission
* [✅] Calculate score
* [✅] Save result
* [✅] Prevent duplicate submission

### Phase 3 — Basic aggregation

* [✅] Average quiz score
* [✅] Highest score
* [✅] Lowest score
* [✅] Number of attempts
* [✅] Top 10 leaderboard

### Phase 4 — `$lookup` and nested data

* [✅] Add usernames to leaderboard
* [✅] Find hardest questions
* [✅] Find easiest questions
* [✅] User quiz history
* [✅] User statistics

### Phase 5 — Advanced aggregation

* [✅] Score distribution
* [✅] Ranking
* [✅] User accuracy
* [✅] Question accuracy
* [✅] `$facet` dashboard
* [🤔] `$setWindowFields`
* [✅] Percentile statistics

### Phase 6 — Backend engineering

* [✅] JWT authentication
* [⚒️] Admin/user roles
* [✅] Pagination
* [✅] MongoDB indexes
* [✅] Error handling
* [❌] pytest tests
* [❌] Docker
* [✅] Environment variables
* [✅] API documentation


Auth middleware
User roles

```from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

app = FastAPI()

class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # 1. Exempt public endpoints (like login, health checks, or docs)
        if request.url.path in ["/login", "/docs", "/openapi.json"]:
            return await call_next(request)
            
        # 2. Extract authorization header
        auth_header = request.headers.get("Authorization")
        
        # 3. Validate token (Mock logic: token must be 'valid-secret-token')
        if not auth_header or auth_header != "Bearer valid-secret-token":
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Invalid or missing authentication token"}
            )
            
        # 4. (Optional) Inject user context into request state for route handlers
        request.state.user = {"id": "123", "username": "alice"}
        
        # 5. Proceed to the next middleware or route handler
        response = await call_next(request)
        return response

# Register the middleware globally
app.add_middleware(AuthMiddleware)

@app.get("/protected")
async def protected_route(request: Request):
    # Access the user data injected by the middleware
    current_user = request.state.user
    return {"message": "Access granted", "user": current_user}

@app.get("/login")
async def login():
    return {"message": "Public login endpoint"}
```



------------------------------------------------



```from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

app = FastAPI()
security = HTTPBearer()

# Reusable authentication dependency function
async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    # Mock token validation logic
    if token != "super-secret-token":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token provided"
        )
    return {"id": "123", "username": "alice"}

# Apply the dependency directly to a specific route
@app.get("/protected-route")
async def get_data(user: dict = Depends(verify_token)):
    return {"message": "Welcome!", "user": user}

# Apply to an entire router / globally if desired
# app = FastAPI(dependencies=[Depends(verify_token)])
```




ADMIN & AUTH = ADMIN VA AUTHORIZED

QUIZZES
- POST   /quizzes (quiz yaratish)                       ---  ADMIN & AUTH ✅
- GET    /quizzes/get-all-quizzes/{page}                ---          AUTH ✅
- GET    /quizzes/{quiz_id}                             ---          AUTH ✅
- DELETE /quizzes/{quiz_id}                             ---  ADMIN & AUTH ✅
- POST   /quizzes/{quiz_id}/start                       ---          AUTH ✅
- POST   /quizzes/{quiz_id}/submit                      ---          AUTH ✅
- GET    /quizzes/{quiz_id}/leaderboard/{page}          ---          AUTH ✅
- GET    /quizzes/{quiz_id}/statistics                  ---  ADMIN & AUTH ✅
- GET    /quizzes/{quiz_id}/attempts-by-score           ---          AUTH ✅
- GET    /quizzes/{quiz_id}/leaderboard-rankings/{page} ---          AUTH ✅
- GET    /quizzes/{quiz_id}/dashboard                   ---          AUTH ✅
- GET    /questions/{quiz_id}/hardest-questions/{page}  ---          AUTH ✅

USERS
- POST   /users                          ---  ANYONE (NO AUTH) ✅
- GET    /users/{user_id}                ---          AUTH ✅ 
- GET    /users/{user_id}/statistics     ---          AUTH ✅
- GET    /users/{user_id}/history/{page} ---          AUTH ✅

AUTH
- POST   /api/auth/login     --- ANYONE ✅

QUESTIONS
- POST   /questions                           ---  ADMIN & AUTH ✅
- GET    /questions/{question_id}             ---  ADMIN & AUTH ✅
- GET    /questions/{question_id}/statistics  ---  ADMIN & AUTH ✅

=== Code Cleanliness ===
ArjanCodes;
1. Write meaningfull names. Variable names, function names, class names, folder names, file names, etc. Remove useless (or easily checkable) fuctions
2. Using comments wisely. Sometimes dont write what the program does, instead write why we need the program
3. Functions/modules should have a single responsibilty.
4. Handle exceptions as seperate logic.
5. format properly

Tech With Tim;
1. negated if statements.
2. better/clean/understandable variable names.
3. break apart large functions to smaller functions.
4. Magic numbers.
5. self documenting codes, removing un-necessary comments. Try not to use comments unless you absolutely have to.