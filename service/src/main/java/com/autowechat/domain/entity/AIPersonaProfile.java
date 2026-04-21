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
@Table(name = "ai_persona_profiles", indexes = {
        @Index(name = "idx_ai_persona_profiles_persona", columnList = "persona_id"),
        @Index(name = "idx_ai_persona_profiles_contact", columnList = "contact_id")
})
public class AIPersonaProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", columnDefinition = "INTEGER")
    private Long id;

    @Column(name = "persona_id", nullable = false, columnDefinition = "INTEGER")
    private Long personaId;

    @Column(name = "contact_id", columnDefinition = "INTEGER")
    private Long contactId;

    @Column(name = "profile_version", nullable = false)
    private Integer profileVersion = 1;

    @Convert(converter = JsonMapConverter.class)
    @Column(name = "summary_json", nullable = false, columnDefinition = "TEXT")
    private Map<String, Object> summaryJson = new HashMap<>();

    @Column(name = "source_message_count", nullable = false)
    private Integer sourceMessageCount = 0;

    @Column(name = "sample_pairs", nullable = false)
    private Integer samplePairs = 0;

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

    public Long getPersonaId() {
        return personaId;
    }

    public void setPersonaId(Long personaId) {
        this.personaId = personaId;
    }

    public Long getContactId() {
        return contactId;
    }

    public void setContactId(Long contactId) {
        this.contactId = contactId;
    }

    public Integer getProfileVersion() {
        return profileVersion;
    }

    public void setProfileVersion(Integer profileVersion) {
        this.profileVersion = profileVersion;
    }

    public Map<String, Object> getSummaryJson() {
        return summaryJson;
    }

    public void setSummaryJson(Map<String, Object> summaryJson) {
        this.summaryJson = summaryJson;
    }

    public Integer getSourceMessageCount() {
        return sourceMessageCount;
    }

    public void setSourceMessageCount(Integer sourceMessageCount) {
        this.sourceMessageCount = sourceMessageCount;
    }

    public Integer getSamplePairs() {
        return samplePairs;
    }

    public void setSamplePairs(Integer samplePairs) {
        this.samplePairs = samplePairs;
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
