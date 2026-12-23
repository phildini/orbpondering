"""Admin configuration for accounts app."""

from django.contrib import admin

from .models import JournalEntry, ReadingHistory, SavedProfile, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "subscription_status", "daily_orb"]
    list_filter = ["subscription_status", "daily_orb"]
    search_fields = ["user__email"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(SavedProfile)
class SavedProfileAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "is_default", "lat", "lon", "house_system", "spread"]
    search_fields = ["name", "user__email"]
    list_filter = ["is_default", "house_system"]


@admin.register(ReadingHistory)
class ReadingHistoryAdmin(admin.ModelAdmin):
    list_display = ["user", "date", "created_at"]
    search_fields = ["user__email"]
    date_hierarchy = "date"


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ["user", "reading", "updated_at"]
    search_fields = ["user__email", "note"]
