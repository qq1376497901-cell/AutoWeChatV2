package com.autowechat.dto.ai;

import java.util.List;

public record AIConfigListResponse(
        List<AIConfigResponse> items,
        int total
) {
}
