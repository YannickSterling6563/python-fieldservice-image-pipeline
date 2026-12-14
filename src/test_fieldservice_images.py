from src.fieldservice_images import WorkOrderPhoto, needs_follow_up


def test_delayed_dispatch_is_marked_for_technician_follow_up():
    photo = WorkOrderPhoto("WO-1", "tech-2", "delayed", False)
    assert needs_follow_up(photo) is True


def test_completed_dispatch_without_request_needs_no_follow_up():
    photo = WorkOrderPhoto("WO-2", "tech-3", "completed", False)
    assert needs_follow_up(photo) is False
