package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AIPersonaProfile;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AIPersonaProfileRepository extends JpaRepository<AIPersonaProfile, Long> {

    Optional<AIPersonaProfile> findFirstByPersonaIdAndContactIdOrderByUpdatedAtDescIdDesc(Long personaId, Long contactId);

    Optional<AIPersonaProfile> findFirstByPersonaIdAndContactIdIsNullOrderByUpdatedAtDescIdDesc(Long personaId);

    void deleteByPersonaIdAndContactId(Long personaId, Long contactId);

    void deleteByPersonaIdAndContactIdIsNull(Long personaId);
}
