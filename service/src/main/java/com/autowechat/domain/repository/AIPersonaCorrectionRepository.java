package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AIPersonaCorrection;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AIPersonaCorrectionRepository extends JpaRepository<AIPersonaCorrection, Long> {

    List<AIPersonaCorrection> findTop20ByPersonaIdAndContactIdOrderByCreatedAtDescIdDesc(Long personaId, Long contactId);

    List<AIPersonaCorrection> findTop20ByPersonaIdAndContactIdIsNullOrderByCreatedAtDescIdDesc(Long personaId);
}
