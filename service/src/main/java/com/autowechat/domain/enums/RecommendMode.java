package com.autowechat.domain.enums;

public enum RecommendMode {
    RECOMMEND,
    SEMI_AUTO,
    AUTO;

    public static RecommendMode from(String value) {
        if (value == null || value.isBlank()) {
            return RECOMMEND;
        }
        String normalized = value.trim().toUpperCase().replace("-", "_");
        for (RecommendMode mode : values()) {
            if (mode.name().equals(normalized)) {
                return mode;
            }
        }
        return RECOMMEND;
    }

    public String apiValue() {
        return name().toLowerCase();
    }
}
