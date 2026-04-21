package com.autowechat.dto.ai;

import java.util.List;

public record AIPersonaListResponse(
        List<AIPersonaResponse> presets,
        List<AIPersonaResponse> customs
) {
}
