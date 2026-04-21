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
@Table(name = "ai_persona_corrections", indexes = {
        @Index(name = "idx_ai_persona_corrections_persona", columnList = "persona_id"),
        @Index(name = "idx_ai_persona_corrections_contact", columnList = "contact_id")
})
public class AIPersonaCorrection {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", columnDefinition = "INTEGER")
    private Long id;

    @Column(name = "persona_id", nullable = false, columnDefinition = "INTEGER")
    private Long personaId;

    @Column(name = "contact_id", columnDefinition = "INTEGER")
    private Long contactId;

    @Column(name = "scope", nullable = false, length = 20)
    private String scope;

    @Column(name = "field_path", nullable = false, length = 200)
    private String fieldPath;

    @Convert(converter = JsonMapConverter.class)
    @Column(name = "old_value_json", columnDefinition = "TEXT")
    private Map<String, Object> oldValueJson = new HashMap<>();

    @Convert(converter = JsonMapConverter.class)
    @Column(name = "new_value_json", nullable = false, columnDefinition = "TEXT")
    private Map<String, Object> newValueJson = new HashMap<>();

    @Column(name = "source_text", columnDefinition = "TEXT")
    private String sourceText;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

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

    public String getScope() {
        return scope;
    }

    public void setScope(String scope) {
        this.scope = scope;
    }

    public String getFieldPath() {
        return fieldPath;
    }

    public void setFieldPath(String fieldPath) {
        this.fieldPath = fieldPath;
    }

    public Map<String, Object> getOldValueJson() {
        return oldValueJson;
    }

    public void setOldValueJson(Map<String, Object> oldValueJson) {
        this.oldValueJson = oldValueJson;
    }

    public Map<String, Object> getNewValueJson() {
        return newValueJson;
    }

    public void setNewValueJson(Map<String, Object> newValueJson) {
        this.newValueJson = newValueJson;
    }

    public String getSourceText() {
        return sourceText;
    }

    public void setSourceText(String sourceText) {
        this.sourceText = sourceText;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
