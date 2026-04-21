package com.autowechat.dto.ai;

import java.time.LocalDateTime;

public record FollowupReminderItem(
        Long contactId,
        String contactName,
        LocalDateTime lastMsgTime,
        String reason,
        String suggestion
) {
}
