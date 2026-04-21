package com.autowechat.dto.ai;

import java.util.List;

public record FollowupRemindersResponse(
        List<FollowupReminderItem> items
) {
}
