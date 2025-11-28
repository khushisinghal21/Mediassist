"""
Authentication Router for MediAssist
Handles user registration, login, and logout.
"""

from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
from datetime import datetime
import re

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.auth_service import (
    verify_password,
    get_password_hash,
    create_access_token,
    decode_access_token
)

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer()


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="Username (3-50 characters)")
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72, description="Password (8-72 characters, bcrypt limit)")
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    
    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        """Validate username format."""
        if not v or not v.strip():
            raise ValueError('Username cannot be empty')
        # Allow alphanumeric, underscore, hyphen, and spaces
        if not re.match(r'^[a-zA-Z0-9_\- ]+$', v):
            raise ValueError('Username can only contain letters, numbers, underscores, hyphens, and spaces')
        if len(v.strip()) < 3:
            raise ValueError('Username must be at least 3 characters long')
        return v.strip()
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        """Validate password strength."""
        if not v or len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        # Bcrypt has a 72-byte limit, so we limit to 72 characters
        # (assuming UTF-8 encoding, 1 char = 1 byte for ASCII)
        if len(v.encode('utf-8')) > 72:
            raise ValueError('Password must be 72 bytes or less (approximately 72 characters for ASCII)')
        # Optional: Add more password strength requirements
        # if not re.search(r'[A-Z]', v):
        #     raise ValueError('Password must contain at least one uppercase letter')
        # if not re.search(r'[a-z]', v):
        #     raise ValueError('Password must contain at least one lowercase letter')
        # if not re.search(r'\d', v):
        #     raise ValueError('Password must contain at least one number')
        return v


class LoginRequest(BaseModel):
    username: str  # Can be username or email
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: Optional[str] = None
    email: Optional[str] = None


class UserResponse(BaseModel):
    user_id: str
    username: Optional[str] = None
    email: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    is_active: bool
    created_at: datetime


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> User:
    """Dependency to get the current authenticated user."""
    # Check if MongoDB is connected
    from app.mongodb import mongodb
    if mongodb.client is None or mongodb.database is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection unavailable. Please check MongoDB connection and try again."
        )
    
    token = credentials.credentials
    payload = decode_access_token(token)
    
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id: str = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user = await UserRepository.find_by_user_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    return user


@router.post("/register", response_model=LoginResponse)
async def register(request: RegisterRequest):
    """Register a new user."""
    # Check if MongoDB is connected
    from app.mongodb import mongodb
    if mongodb.client is None or mongodb.database is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection unavailable. Please check MongoDB connection and try again."
        )
    
    try:
        # Validate username format (additional check)
        if not request.username or len(request.username.strip()) < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username must be at least 3 characters long"
            )
        
        # Validate password length (additional check)
        if not request.password or len(request.password) < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password must be at least 8 characters long"
            )
        # Check bcrypt 72-byte limit
        if len(request.password.encode('utf-8')) > 72:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password must be 72 bytes or less (approximately 72 characters)"
            )
        
        # Check if username already exists
        existing_user = await User.find_one(User.username == request.username)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already registered. Please choose a different username."
            )
        
        # Check if email already exists
        existing_email = await User.find_one(User.email == request.email)
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered. Please use a different email or try logging in."
            )
        
        # Generate user_id from username (sanitize)
        user_id = re.sub(r'[^a-zA-Z0-9_]', '_', request.username.lower().strip())
        user_id = re.sub(r'_+', '_', user_id)  # Replace multiple underscores with single
        user_id = user_id.strip('_')  # Remove leading/trailing underscores
        
        # Ensure user_id is not empty
        if not user_id:
            user_id = f"user_{request.username.lower().replace(' ', '_')}"
        
        # Check if user_id already exists
        existing_user_id = await UserRepository.find_by_user_id(user_id)
        if existing_user_id:
            # Append number if exists
            counter = 1
            while existing_user_id:
                user_id = f"{user_id}_{counter}"
                existing_user_id = await UserRepository.find_by_user_id(user_id)
                counter += 1
                if counter > 100:  # Safety limit
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Unable to generate unique user ID. Please try a different username."
                    )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Registration validation error: {str(e)}"
        )
    
    try:
        # Hash password - get_password_hash will handle truncation to 72 bytes automatically
        password_hash = get_password_hash(request.password)
        
        # Create user
        from app.models.user import UserProfile
        profile = UserProfile(
            first_name=request.first_name,
            last_name=request.last_name
        )
        
        user = User(
            user_id=user_id,
            username=request.username,
            email=request.email,
            password_hash=password_hash,
            profile=profile
        )
        
        # Save user to MongoDB
        await user.save()
        
        # Create access token
        access_token = create_access_token(data={"sub": user_id})
        
        return LoginResponse(
            access_token=access_token,
            user_id=user_id,
            username=user.username,
            email=user.email
        )
    except Exception as e:
        import traceback
        print(f"[Auth] Error during user registration: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create user account: {str(e)}"
        )


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    """Login with username/email and password."""
    # Check if MongoDB is connected
    from app.mongodb import mongodb
    if mongodb.client is None or mongodb.database is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection unavailable. Please check MongoDB connection and try again."
        )
    
    # Try to find user by username or email
    # Beanie doesn't support OR directly, so we try both
    user = await User.find_one(User.username == request.username)
    if not user:
        user = await User.find_one(User.email == request.username)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    if not user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not set up with password. Please register first."
        )
    
    # Verify password
    if not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    # Update last login
    user.last_login = datetime.utcnow()
    await user.save()
    
    # Create access token
    access_token = create_access_token(data={"sub": user.user_id})
    
    return LoginResponse(
        access_token=access_token,
        user_id=user.user_id,
        username=user.username,
        email=user.email
    )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information."""
    return UserResponse(
        user_id=current_user.user_id,
        username=current_user.username,
        email=current_user.email,
        first_name=current_user.profile.first_name if current_user.profile else None,
        last_name=current_user.profile.last_name if current_user.profile else None,
        is_active=current_user.is_active,
        created_at=current_user.created_at
    )


@router.post("/logout")
async def logout(current_user: User = Depends(get_current_user)):
    """Logout (client should discard token)."""
    # In a stateless JWT system, logout is handled client-side
    # But we can update last_login or add token blacklisting here if needed
    return {"message": "Successfully logged out"}

