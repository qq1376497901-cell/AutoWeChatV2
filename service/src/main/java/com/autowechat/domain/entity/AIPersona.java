package com.autowechat.domain.entity;

import com.autowechat.support.JsonStringListConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "ai_personas")
public class AIPersona {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", columnDefinition = "INTEGER")
    private Long id;

    @Column(name = "name", nullable = false, length = 100)
    private String name;

    @Column(name = "icon", length = 16)
    private String icon = "🤖";

    @Column(name = "description", nullable = false, columnDefinition = "TEXT")
    private String description;

    @Convert(converter = JsonStringListConverter.class)
    @Column(name = "tone_examples", columnDefinition = "TEXT")
    private List<String> toneExamples = new ArrayList<>();

    @Convert(converter = JsonStringListConverter.class)
    @Column(name = "do_list", columnDefinition = "TEXT")
    private List<String> doList = new ArrayList<>();

    @Convert(converter = JsonStringListConverter.class)
    @Column(name = "dont_list", columnDefinition = "TEXT")
    private List<String> dontList = new ArrayList<>();

    @Column(name = "is_preset", nullable = false)
    private Boolean isPreset = false;

    @Column(name = "is_active", nullable = false)
    private Boolean isActive = false;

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

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getIcon() {
        return icon;
    }

    public void setIcon(String icon) {
        this.icon = icon;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }

    public List<String> getToneExamples() {
        return toneExamples;
    }

    public void setToneExamples(List<String> toneExamples) {
        this.toneExamples = toneExamples;
    }

    public List<String> getDoList() {
        return doList;
    }

    public void setDoList(List<String> doList) {
        this.doList = doList;
    }

    public List<String> getDontList() {
        return dontList;
    }

    public void setDontList(List<String> dontList) {
        this.dontList = dontList;
    }

    public Boolean getPreset() {
        return isPreset;
    }

    public void setPreset(Boolean preset) {
        isPreset = preset;
    }

    public Boolean getActive() {
        return isActive;
    }

    public void setActive(Boolean active) {
        isActive = active;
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
