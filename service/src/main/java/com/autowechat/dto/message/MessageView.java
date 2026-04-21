package com.autowechat.dto.message;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.LocalDateTime;

public record MessageView(
        Long id,
        @JsonProperty("wechat_seq") Long wechatSeq,
        @JsonProperty("talker_wxid") String talkerWxid,
        @JsonProperty("sender_wxid") String senderWxid,
        @JsonProperty("sender_name") String senderName,
        @JsonProperty("is_self") Boolean isSelf,
        @JsonProperty("msg_type") Integer msgType,
        String content,
        @JsonProperty("msg_time") LocalDateTime msgTime,
        @JsonProperty("is_read") Boolean isRead
) {
}

