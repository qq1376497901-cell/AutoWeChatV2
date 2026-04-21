package com.autowechat.domain.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.Table;
import java.time.LocalDateTime;

@Entity
@Table(name = "ai_recommend_modes", indexes = {
        @Index(name = "idx_ai_recommend_modes_contact", columnList = "contact_id")
})
public class AIRecommendationMode {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", columnDefinition = "INTEGER")
    private Long id;

    @Column(name = "contact_id", columnDefinition = "INTEGER")
    private Long contactId;

    @Column(name = "mode", nullable = false, length = 20)
    private String mode = "recommend";

    @Column(name = "enabled", nullable = false)
    private Boolean enabled = true;

    @Column(name = "confidence_threshold", nullable = false)
    private Double confidenceThreshold = 0.85;

    @Column(name = "cooldown_seconds", nullable = false)
    private Integer cooldownSeconds = 120;

    @Column(name = "allow_auto_send", nullable = false)
    private Boolean allowAutoSend = false;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getContactId() {
        return contactId;
    }

    public void setContactId(Long contactId) {
        this.contactId = contactId;
    }

    public String getMode() {
        return mode;
    }

    public void setMode(String mode) {
        this.mode = mode;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public Double getConfidenceThreshold() {
        return confidenceThreshold;
    }

    public void setConfidenceThreshold(Double confidenceThreshold) {
        this.confidenceThreshold = confidenceThreshold;
    }

    public Integer getCooldownSeconds() {
        return cooldownSeconds;
    }

    public void setCooldownSeconds(Integer cooldownSeconds) {
        this.cooldownSeconds = cooldownSeconds;
    }

    public Boolean getAllowAutoSend() {
        return allowAutoSend;
    }

    public void setAllowAutoSend(Boolean allowAutoSend) {
        this.allowAutoSend = allowAutoSend;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public LocalDateTime getUpdatedAt() {
        return updatedAt;
    }

    public void setUpdatedAt(LocalDateTime updatedAt) {
        this.updatedAt = updatedAt;
    }
}
