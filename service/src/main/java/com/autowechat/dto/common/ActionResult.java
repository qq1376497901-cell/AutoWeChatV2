package com.autowechat.dto.common;

import com.fasterxml.jackson.databind.JsonNode;

public record ActionResult(
        boolean success,
        String message,
        JsonNode request
) {
}
