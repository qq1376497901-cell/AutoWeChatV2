package com.autowechat.controller;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RootController {

    /**
     * 根路径信息接口，用于返回服务名称和版本标识。
     */
    @GetMapping("/")
    public RootInfoResult root() {
        return new RootInfoResult("AutoWeChat", "java-migration");
    }

    /**
     * 健康检查接口，用于探活。
     */
    @GetMapping("/health")
    public HealthResult health() {
        return new HealthResult("healthy");
    }

    public record RootInfoResult(String name, String version) {
    }

    public record HealthResult(String status) {
    }
}
