package com.autowechat.dto.contact;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.LocalDateTime;

public record ContactView(
        Long id,
        @JsonProperty("user_name") String userName,
        @JsonProperty("user_type") String userType,
        @JsonProperty("nick_name") String nickName,
        String alias,
        String remark,
        @JsonProperty("is_friend") Boolean isFriend,
        String level,
        String description,
        @JsonProperty("is_starred") Boolean isStarred,
        @JsonProperty("last_msg_time") LocalDateTime lastMsgTime,
        @JsonProperty("last_msg_content") String lastMsgContent,
        @JsonProperty("unread_count") Integer unreadCount,
        @JsonProperty("owner_wxid") String ownerWxid,
        @JsonProperty("created_at") LocalDateTime createdAt,
        @JsonProperty("updated_at") LocalDateTime updatedAt
) {
}
