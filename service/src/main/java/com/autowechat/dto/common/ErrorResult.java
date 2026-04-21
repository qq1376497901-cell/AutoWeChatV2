package com.autowechat.dto.common;

public record ErrorResult(
        String error,
        String message,
        String timestamp,
        int status
) {
}
