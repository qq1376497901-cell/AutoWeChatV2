package com.autowechat.dto.contact;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record WechatContactPayload(
        String userName,
        String nickName,
        String alias,
        String remark,
        Boolean isFriend
) {
}
