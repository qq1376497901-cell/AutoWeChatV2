package com.autowechat.support;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class ProfileSummaryHelper {

    private ProfileSummaryHelper() {
    }

    public static Map<String, Object> emptySummaryV2(String personaName, Long contactId) {
        Map<String, Object> root = new LinkedHashMap<>();
        root.put("version", 2);

        Map<String, Object> personaLayers = new LinkedHashMap<>();
        personaLayers.put("layer0_hard_rules", List.of(
                "Do not provide password/verification code/bank card related content.",
                "Do not fabricate facts not present in conversation context."
        ));
        personaLayers.put("layer1_identity", Map.of(
                "persona_name", personaName == null ? "" : personaName,
                "contact_scope", contactId == null ? "global" : "contact:" + contactId
        ));
        personaLayers.put("layer2_style", new LinkedHashMap<>());
        personaLayers.put("layer3_emotion", new LinkedHashMap<>());
        personaLayers.put("layer4_relationship_behavior", new LinkedHashMap<>());

        Map<String, Object> memory = new LinkedHashMap<>();
        memory.put("timeline", new ArrayList<>());
        memory.put("ongoing_topics", new ArrayList<>());
        memory.put("preferences", new ArrayList<>());
        memory.put("conflict_patterns", new ArrayList<>());
        memory.put("highlights", new ArrayList<>());

        root.put("persona_layers", personaLayers);
        root.put("memory_profile", memory);
        root.put("corrections", new ArrayList<>());
        root.put("conflict_candidates", new ArrayList<>());
        root.put("evidence", new LinkedHashMap<>(Map.of(
                "source_message_count", 0,
                "sample_pairs", 0,
                "last_message_id", 0
        )));
        return root;
    }

    @SuppressWarnings("unchecked")
    public static Map<String, Object> normalizeSummaryV2(Map<String, Object> source) {
        Map<String, Object> src = source == null ? Map.of() : source;
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("version", asInt(src.get("version"), 1));

        Map<String, Object> personaLayers = asMap(src.get("persona_layers"));
        Map<String, Object> layer2 = asMap(personaLayers.get("layer2_style"));
        Map<String, Object> layer4 = asMap(personaLayers.get("layer4_relationship_behavior"));

        Map<String, Object> normalizedPersonaLayers = new LinkedHashMap<>();
        normalizedPersonaLayers.put("layer0_hard_rules", mergeUniqueStrings(asStringList(personaLayers.get("layer0_hard_rules")), List.of(), 20));
        normalizedPersonaLayers.put("layer1_identity", asMap(personaLayers.get("layer1_identity")));
        normalizedPersonaLayers.put("layer2_style", layer2);
        normalizedPersonaLayers.put("layer3_emotion", asMap(personaLayers.get("layer3_emotion")));
        normalizedPersonaLayers.put("layer4_relationship_behavior", layer4);

        Map<String, Object> memoryProfile = asMap(src.get("memory_profile"));
        Map<String, Object> normalizedMemory = new LinkedHashMap<>();
        normalizedMemory.put("timeline", mergeUniqueStrings(asStringList(memoryProfile.get("timeline")), List.of(), 20));
        normalizedMemory.put("ongoing_topics", mergeUniqueStrings(asStringList(memoryProfile.get("ongoing_topics")), List.of(), 10));
        normalizedMemory.put("preferences", mergeUniqueStrings(asStringList(memoryProfile.get("preferences")), List.of(), 10));
        normalizedMemory.put("conflict_patterns", mergeUniqueStrings(asStringList(memoryProfile.get("conflict_patterns")), List.of(), 10));
        normalizedMemory.put("highlights", mergeUniqueStrings(asStringList(memoryProfile.get("highlights")), List.of(), 10));

        out.put("persona_layers", normalizedPersonaLayers);
        out.put("memory_profile", normalizedMemory);
        out.put("corrections", asObjectList(src.get("corrections")));
        out.put("conflict_candidates", mergeUniqueStrings(asStringList(src.get("conflict_candidates")), List.of(), 20));

        Map<String, Object> evidence = asMap(src.get("evidence"));
        out.put("evidence", new LinkedHashMap<>(Map.of(
                "source_message_count", asInt(evidence.get("source_message_count"), 0),
                "sample_pairs", asInt(evidence.get("sample_pairs"), 0),
                "last_message_id", asInt(evidence.get("last_message_id"), 0)
        )));
        return out;
    }

    @SuppressWarnings("unchecked")
    public static Map<String, Object> applyCorrection(Map<String, Object> summary, String fieldPath, Object newValue) {
        Map<String, Object> normalized = normalizeSummaryV2(summary);
        if (fieldPath == null || fieldPath.isBlank()) {
            return normalized;
        }
        String normalizedPath = fieldPath.trim();
        if (normalizedPath.startsWith("persona.")) {
            normalizedPath = normalizedPath.replaceFirst("persona\\.", "persona_layers.");
        } else if (normalizedPath.startsWith("memory.")) {
            normalizedPath = normalizedPath.replaceFirst("memory\\.", "memory_profile.");
        }

        String[] parts = normalizedPath.split("\\.");
        Map<String, Object> cursor = normalized;
        for (int i = 0; i < parts.length - 1; i++) {
            String key = parts[i].trim();
            Object next = cursor.get(key);
            if (!(next instanceof Map<?, ?>)) {
                Map<String, Object> created = new LinkedHashMap<>();
                cursor.put(key, created);
                cursor = created;
            } else {
                cursor = (Map<String, Object>) next;
            }
        }

        String leaf = parts[parts.length - 1].trim();
        if (isListField(leaf)) {
            List<String> current = asStringList(cursor.get(leaf));
            List<String> incoming = asStringList(newValue);
            if (incoming.isEmpty() && newValue instanceof String s && !s.isBlank()) {
                incoming = List.of(s.trim());
            }
            cursor.put(leaf, mergeUniqueStrings(incoming, current, 20));
        } else {
            cursor.put(leaf, newValue);
        }
        return normalized;
    }

    public static List<String> mergeUniqueStrings(List<String> first, List<String> second, int limit) {
        Set<String> seen = new LinkedHashSet<>();
        List<String> out = new ArrayList<>();
        int cap = Math.max(1, limit);
        for (String item : first) {
            String v = normalizeString(item);
            if (v.isEmpty() || seen.contains(v)) {
                continue;
            }
            seen.add(v);
            out.add(v);
            if (out.size() >= cap) {
                return out;
            }
        }
        for (String item : second) {
            String v = normalizeString(item);
            if (v.isEmpty() || seen.contains(v)) {
                continue;
            }
            seen.add(v);
            out.add(v);
            if (out.size() >= cap) {
                return out;
            }
        }
        return out;
    }

    public static List<String> asStringList(Object value) {
        if (!(value instanceof List<?> list)) {
            return new ArrayList<>();
        }
        List<String> out = new ArrayList<>();
        for (Object item : list) {
            String v = normalizeString(item);
            if (!v.isEmpty()) {
                out.add(v);
            }
        }
        return out;
    }

    @SuppressWarnings("unchecked")
    public static List<Map<String, Object>> asObjectList(Object value) {
        if (!(value instanceof List<?> list)) {
            return new ArrayList<>();
        }
        List<Map<String, Object>> out = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof Map<?, ?> map) {
                out.add((Map<String, Object>) map);
            }
        }
        return out;
    }

    @SuppressWarnings("unchecked")
    public static Map<String, Object> asMap(Object value) {
        if (!(value instanceof Map<?, ?> map)) {
            return new LinkedHashMap<>();
        }
        return new LinkedHashMap<>((Map<String, Object>) map);
    }

    public static int asInt(Object value, int defaultValue) {
        if (value instanceof Number n) {
            return n.intValue();
        }
        try {
            return Integer.parseInt(String.valueOf(value));
        } catch (Exception ignore) {
            return defaultValue;
        }
    }

    private static String normalizeString(Object value) {
        if (value == null) {
            return "";
        }
        return String.valueOf(value).trim();
    }

    private static boolean isListField(String leaf) {
        return Set.of(
                "layer0_hard_rules",
                "opening_phrases",
                "ending_phrases",
                "emoji_preference",
                "common_phrases",
                "active_hours",
                "timeline",
                "ongoing_topics",
                "preferences",
                "conflict_patterns",
                "highlights"
        ).contains(leaf);
    }
}
