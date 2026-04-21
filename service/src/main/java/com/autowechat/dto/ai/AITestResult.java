package com.autowechat.dto.ai;

import java.util.Map;

public record AITestResult(
        boolean success,
        String message,
        Map<String, Object> modelInfo,
        Integer responseTime
) {
}
