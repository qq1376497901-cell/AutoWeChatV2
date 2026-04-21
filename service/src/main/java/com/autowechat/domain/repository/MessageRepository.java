package com.autowechat.domain.repository;

import com.autowechat.domain.entity.Message;
import java.time.LocalDateTime;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface MessageRepository extends JpaRepository<Message, Long> {

    List<Message> findByTalkerIdOrderByMsgTimeDescIdDesc(Long talkerId, Pageable pageable);
    List<Message> findByTalkerIdOrderByMsgTimeAscIdAsc(Long talkerId);
    List<Message> findByWechatSeqIn(List<Long> wechatSeqs);
    long countByTalkerId(Long talkerId);

    @Query("select m from Message m where m.talkerId = :talkerId and m.isSelf = true and m.msgTime >= :start order by m.msgTime asc, m.id asc")
    List<Message> findSelfMessages(@Param("talkerId") Long talkerId, @Param("start") LocalDateTime start);

    @Query("select m from Message m where m.talkerId = :talkerId and m.msgTime >= :start order by m.msgTime asc, m.id asc")
    List<Message> findRecentMessages(@Param("talkerId") Long talkerId, @Param("start") LocalDateTime start);

    @Query("""
            select m from Message m
            where (:contactId is null or m.talkerId = :contactId)
              and m.msgTime >= :start
            order by m.msgTime asc, m.id asc
            """)
    List<Message> findMessagesForTraining(
            @Param("contactId") Long contactId,
            @Param("start") LocalDateTime start,
            Pageable pageable
    );

    @Query("""
            select m from Message m
            where (:contactId is null or m.talkerId = :contactId)
              and m.id > :lastMessageId
            order by m.msgTime asc, m.id asc
            """)
    List<Message> findIncrementalMessagesForTraining(
            @Param("contactId") Long contactId,
            @Param("lastMessageId") Long lastMessageId,
            Pageable pageable
    );

    @Query("select max(m.id) from Message m where m.talkerId = :talkerId")
    Long findMaxIdByTalkerId(@Param("talkerId") Long talkerId);

    long countByTalkerIdAndMsgTimeAfter(Long talkerId, LocalDateTime start);

    long countByMsgTimeAfter(LocalDateTime start);

    @Query("select count(distinct m.talkerId) from Message m where m.msgTime >= :start")
    long countDistinctTalkersAfter(@Param("start") LocalDateTime start);

    long countByTalkerIdAndIsSelfAndMsgTimeAfter(Long talkerId, Boolean isSelf, LocalDateTime start);
}
