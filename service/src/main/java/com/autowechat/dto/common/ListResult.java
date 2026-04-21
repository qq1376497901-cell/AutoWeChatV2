package com.autowechat.dto.common;

import java.util.List;

public record ListResult<T>(List<T> items) {
}
