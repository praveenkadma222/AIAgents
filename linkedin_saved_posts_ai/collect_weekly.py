"""Weekly collector entry point for Windows Task Scheduler."""
from app import collect_saved_posts

if __name__ == "__main__":
    new_count, updated_count, message = collect_saved_posts()
    print(message)
