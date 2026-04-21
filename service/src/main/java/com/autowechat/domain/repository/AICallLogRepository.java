package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AICallLog;
import java.time.LocalDateTime;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface AICallLogRepository extends JpaRepository<AICallLog, Long> {

    @Transactional
    @Modifying
    @Query("delete from AICallLog l")
    int deleteAllLogs();

    @Transactional
    @Modifying
    @Query("delete from AICallLog l where l.createdAt <= :before")
    int deleteByCreatedAtBeforeOrEqual(@Param("before") LocalDateTime before);
}
