package com.autowechat.domain.entity;

import com.autowechat.support.JsonMapConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.Table;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.Map;

@Entity
@Table(name = "ai_call_logs", indexes = {
        @Index(name = "idx_ai_call_logs_trace", columnList = "trace_id"),
        @Index(name = "idx_ai_call_logs_scene", columnList = "scene"),
        @Index(name = "idx_ai_call_logs_created", columnList = "created_at")
})
public class AICallLog {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", columnDefinition = "INTEGER")
    private Long id;

    @Column(name = "trace_id", nullable = false, length = 64)
    private String traceId;

    @Column(name = "scene", nullable = false, length = 50)
    private String scene;

    @Column(name = "config_id", columnDefinition = "INTEGER")
    private Long configId;

    @Column(name = "provider", length = 50)
    private String provider;

    @Column(name = "model", length = 120)
    private String model;

    @Column(name = "url", nullable = false, length = 1000)
    private String url;

    @Column(name = "method", nullable = false, length = 16)
    private String method;

    @Column(name = "attempt_label", nullable = false, length = 32)
    private String attemptLabel;

    @Column(name = "attempt_index", nullable = false)
    private Integer attemptIndex;

    @Convert(converter = JsonMapConverter.class)
    @Column(name = "request_headers_json", columnDefinition = "TEXT")
    private Map<String, Object> requestHeadersJson = new HashMap<>();

    @Convert(converter = JsonMapConverter.class)
    @Column(name = "request_body_json", columnDefinition = "TEXT")
    private Map<String, Object> requestBodyJson = new HashMap<>();

    @Column(name = "response_status_code")
    private Integer responseStatusCode;

    @Convert(converter = JsonMapConverter.class)
    @Column(name = "response_headers_json", columnDefinition = "TEXT")
    private Map<String, Object> responseHeadersJson = new HashMap<>();

    @Column(name = "response_body_text", columnDefinition = "TEXT")
    private String responseBodyText;

    @Column(name = "success", nullable = false)
    private Boolean success = false;

    @Column(name = "error_message", columnDefinition = "TEXT")
    private String errorMessage;

    @Column(name = "duration_ms")
    private Integer durationMs;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getTraceId() {
        return traceId;
    }

    public void setTraceId(String traceId) {
        this.traceId = traceId;
    }

    public String getScene() {
        return scene;
    }

    public void setScene(String scene) {
        this.scene = scene;
    }

    public Long getConfigId() {
        return configId;
    }

    public void setConfigId(Long configId) {
        this.configId = configId;
    }

    public String getProvider() {
        return provider;
    }

    public void setProvider(String provider) {
        this.provider = provider;
    }

    public String getModel() {
        return model;
    }

    public void setModel(String model) {
        this.model = model;
    }

    public String getUrl() {
        return url;
    }

    public void setUrl(String url) {
        this.url = url;
    }

    public String getMethod() {
        return method;
    }

    public void setMethod(String method) {
        this.method = method;
    }

    public String getAttemptLabel() {
        return attemptLabel;
    }

    public void setAttemptLabel(String attemptLabel) {
        this.attemptLabel = attemptLabel;
    }

    public Integer getAttemptIndex() {
        return attemptIndex;
    }

    public void setAttemptIndex(Integer attemptIndex) {
        this.attemptIndex = attemptIndex;
    }

    public Map<String, Object> getRequestHeadersJson() {
        return requestHeadersJson;
    }

    public void setRequestHeadersJson(Map<String, Object> requestHeadersJson) {
        this.requestHeadersJson = requestHeadersJson;
    }

    public Map<String, Object> getRequestBodyJson() {
        return requestBodyJson;
    }

    public void setRequestBodyJson(Map<String, Object> requestBodyJson) {
        this.requestBodyJson = requestBodyJson;
    }

    public Integer getResponseStatusCode() {
        return responseStatusCode;
    }

    public void setResponseStatusCode(Integer responseStatusCode) {
        this.responseStatusCode = responseStatusCode;
    }

    public Map<String, Object> getResponseHeadersJson() {
        return responseHeadersJson;
    }

    public void setResponseHeadersJson(Map<String, Object> responseHeadersJson) {
        this.responseHeadersJson = responseHeadersJson;
    }

    public String getResponseBodyText() {
        return responseBodyText;
    }

    public void setResponseBodyText(String responseBodyText) {
        this.responseBodyText = responseBodyText;
    }

    public Boolean getSuccess() {
        return success;
    }

    public void setSuccess(Boolean success) {
        this.success = success;
    }

    public String getErrorMessage() {
        return errorMessage;
    }

    public void setErrorMessage(String errorMessage) {
        this.errorMessage = errorMessage;
    }

    public Integer getDurationMs() {
        return durationMs;
    }

    public void setDurationMs(Integer durationMs) {
        this.durationMs = durationMs;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
