"""
User Repository for MongoDB operations
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from app.models.user import User, NotificationPreferences, UserProfile


class UserRepository:
    """Repository for User document operations."""
    
    @staticmethod
    async def create_user(
        user_id: str,
        username: Optional[str] = None,
        email: Optional[str] = None,
        profile: Optional[UserProfile] = None,
        notifications: Optional[NotificationPreferences] = None
    ) -> User:
        """Create a new user."""
        user = User(
            user_id=user_id,
            username=username,
            email=email,
            profile=profile or UserProfile(),
            notifications=notifications or NotificationPreferences()
        )
        
        await user.save()
        print(f"[UserRepository] Created user: {user_id}")
        return user
    
    @staticmethod
    async def find_by_user_id(user_id: str) -> Optional[User]:
        """Find user by user_id."""
        return await User.find_by_user_id(user_id)
    
    @staticmethod
    async def get_or_create_user(user_id: str, **kwargs) -> User:
        """Get existing user or create new one if not found."""
        user = await User.find_by_user_id(user_id)
        if user is None:
            # Create new user with default values
            user = await UserRepository.create_user(
                user_id=user_id,
                username=kwargs.get('username', f"user_{user_id}"),
                email=kwargs.get('email'),
                profile=kwargs.get('profile'),
                notifications=kwargs.get('notifications')
            )
        return user
    
    @staticmethod
    async def find_by_email(email: str) -> Optional[User]:
        """Find user by email."""
        return await User.find_one(User.email == email)
    
    @staticmethod
    async def find_by_username(username: str) -> Optional[User]:
        """Find user by username."""
        return await User.find_one(User.username == username)
    
    @staticmethod
    async def find_all_active() -> List[User]:
        """Find all active users."""
        return await User.find_active_users()
    
    @staticmethod
    async def update_user(
        user_id: str,
        **updates
    ) -> Optional[User]:
        """Update user with provided fields."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return None
        
        # Update fields
        for field, value in updates.items():
            if hasattr(user, field):
                setattr(user, field, value)
        
        user.update_timestamp()
        await user.save()
        
        print(f"[UserRepository] Updated user: {user_id}")
        return user
    
    @staticmethod
    async def update_notification_preferences(
        user_id: str,
        phone_number: Optional[str] = None,
        email_address: Optional[str] = None,
        enable_local_voice: bool = True,
        enable_twilio_calls: bool = False,
        enable_email: bool = False
    ) -> Optional[User]:
        """Update user notification preferences."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return None
        
        await user.update_notification_preferences(
            phone_number=phone_number,
            email_address=email_address,
            enable_local_voice=enable_local_voice,
            enable_twilio_calls=enable_twilio_calls,
            enable_email=enable_email
        )
        
        return user
    
    @staticmethod
    async def add_medical_condition(user_id: str, condition: str) -> Optional[User]:
        """Add medical condition to user profile."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return None
        
        await user.add_medical_condition(condition)
        return user
    
    @staticmethod
    async def add_allergy(user_id: str, allergy: str) -> Optional[User]:
        """Add allergy to user profile."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return None
        
        await user.add_allergy(allergy)
        return user
    
    @staticmethod
    async def add_current_medication(user_id: str, medication: str) -> Optional[User]:
        """Add current medication to user profile."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return None
        
        await user.add_current_medication(medication)
        return user
    
    @staticmethod
    async def update_health_metric(user_id: str, metric_name: str, value: Any) -> Optional[User]:
        """Update health metric for user."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return None
        
        await user.update_health_metric(metric_name, value)
        return user
    
    @staticmethod
    async def deactivate_user(user_id: str) -> bool:
        """Deactivate user account."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return False
        
        user.is_active = False
        user.update_timestamp()
        await user.save()
        
        print(f"[UserRepository] Deactivated user: {user_id}")
        return True
    
    @staticmethod
    async def delete_user(user_id: str) -> bool:
        """Delete user account."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return False
        
        await user.delete()
        print(f"[UserRepository] Deleted user: {user_id}")
        return True
    
    @staticmethod
    async def get_user_stats(user_id: str) -> Dict[str, Any]:
        """Get user statistics."""
        user = await User.find_by_user_id(user_id)
        if not user:
            return {}
        
        return {
            "user_id": user.user_id,
            "username": user.username,
            "email": user.email,
            "full_name": user.get_full_name(),
            "is_active": user.is_active,
            "created_at": user.created_at,
            "last_login": user.last_login,
            "medical_conditions_count": len(user.profile.medical_conditions),
            "allergies_count": len(user.profile.allergies),
            "current_medications_count": len(user.profile.current_medications),
            "health_metrics_count": len(user.health_metrics),
            "notification_preferences": {
                "local_voice": user.notifications.enable_local_voice,
                "twilio_calls": user.notifications.enable_twilio_calls,
                "email": user.notifications.enable_email,
                "phone_configured": user.notifications.phone_number is not None,
                "email_configured": user.notifications.email_address is not None
            }
        }
    
    @staticmethod
    async def search_users(query: str, limit: int = 10) -> List[User]:
        """Search users by name, username, or email."""
        # This is a simple text search - in production you might want to use MongoDB's text search
        users = await User.find(
            User.is_active == True
        ).limit(limit).to_list()
        
        # Filter by query
        filtered_users = []
        query_lower = query.lower()
        
        for user in users:
            if (
                query_lower in user.user_id.lower() or
                (user.username and query_lower in user.username.lower()) or
                (user.email and query_lower in user.email.lower()) or
                (user.profile.first_name and query_lower in user.profile.first_name.lower()) or
                (user.profile.last_name and query_lower in user.profile.last_name.lower())
            ):
                filtered_users.append(user)
        
        return filtered_users[:limit]
    
    @staticmethod
    async def get_users_with_notifications() -> List[User]:
        """Get users who have notifications enabled."""
        return await User.find(
            User.notifications.enable_local_voice == True
        ).to_list()


# Global repository instance
user_repository = UserRepository()
