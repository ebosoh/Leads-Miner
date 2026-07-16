import json
import os

PROGRESS_FILE = 'scraping_progress.json'

class ProgressManager:
    def __init__(self, file_path=PROGRESS_FILE):
        self.file_path = file_path
        self.progress = self._load_file()

    def _load_file(self):
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _save_file(self):
        try:
            with open(self.file_path, 'w') as f:
                json.dump(self.progress, f, indent=4)
        except IOError as e:
            print(f"Error saving progress file: {e}")

    def is_completed(self, city, keyword, unit):
        task_id = self._get_task_id(city, keyword, unit)
        return task_id in self.progress

    def save_progress(self, city, keyword, unit):
        task_id = self._get_task_id(city, keyword, unit)
        if task_id not in self.progress:
            self.progress.append(task_id)
            self._save_file()

    def clear_progress(self):
        self.progress = []
        if os.path.exists(self.file_path):
            try:
                os.remove(self.file_path)
            except IOError as e:
                print(f"Error removing progress file: {e}")

    def _get_task_id(self, city, keyword, unit):
        # Create a unique string identifier for the task
        return f"{city.strip().lower()}|{keyword.strip().lower()}|{unit.strip().lower()}"

    def get_completed_count(self):
        return len(self.progress)
