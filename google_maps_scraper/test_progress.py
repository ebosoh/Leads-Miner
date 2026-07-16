import os
from progress_manager import ProgressManager

def test_progress_manager():
    test_file = 'test_progress.json'
    if os.path.exists(test_file):
        os.remove(test_file)
    
    pm = ProgressManager(test_file)
    
    # Test initial state
    assert pm.get_completed_count() == 0
    assert not pm.is_completed("New York", "Bakery", "Brooklyn")
    
    # Test saving progress
    pm.save_progress("New York", "Bakery", "Brooklyn")
    assert pm.is_completed("New York", "Bakery", "Brooklyn")
    assert pm.get_completed_count() == 1
    
    # Test case insensitivity and stripping
    assert pm.is_completed("  NEW YORK  ", "bakery", "brooklyn")
    
    # Test persistence
    pm2 = ProgressManager(test_file)
    assert pm2.is_completed("New York", "Bakery", "Brooklyn")
    assert pm2.get_completed_count() == 1
    
    # Test clearing progress
    pm2.clear_progress()
    assert pm2.get_completed_count() == 0
    assert not os.path.exists(test_file)
    
    print("All ProgressManager tests passed!")

if __name__ == "__main__":
    test_progress_manager()
