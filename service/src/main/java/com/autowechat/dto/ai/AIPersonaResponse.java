package com.autowechat.dto.ai;

import java.time.LocalDateTime;
import java.util.List;

public record AIPersonaResponse(
        Long id,
        String name,
        String icon,
        String description,
        List<String> toneExamples,
        List<String> doList,
        List<String> dontList,
        Boolean isPreset,
        Boolean isActive,
        LocalDateTime createdAt
) {
}
