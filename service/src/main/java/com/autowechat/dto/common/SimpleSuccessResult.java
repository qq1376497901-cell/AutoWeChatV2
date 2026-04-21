package com.autowechat.dto.common;

public record SimpleSuccessResult(boolean success) {
    public static SimpleSuccessResult ok() {
        return new SimpleSuccessResult(true);
    }
}
