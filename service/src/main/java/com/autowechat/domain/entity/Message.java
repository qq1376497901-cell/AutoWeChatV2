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
@Table(name = "messages", indexes = {
        @Index(name = "idx_messages_talker_id", columnList = "talker_id"),
        @Index(name = "idx_messages_msg_time", columnList = "msg_time"),
        @Index(name = "idx_messages_wechat_seq", columnList = "wechat_seq", unique = true)
})
public class Message {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", columnDefinition = "INTEGER")
    private Long id;

    @Column(name = "wechat_seq", unique = true)
    private Long wechatSeq;

    @Column(name = "wechat_msg_id")
    private Long wechatMsgId;

    @Column(name = "talker_id", nullable = false, columnDefinition = "INTEGER")
    private Long talkerId;

    @Column(name = "talker_wxid", nullable = false, length = 255)
    private String talkerWxid;

    @Column(name = "is_chatroom", nullable = false)
    private Boolean isChatroom = false;

    @Column(name = "sender_wxid", length = 255)
    private String senderWxid;

    @Column(name = "sender_name", length = 255)
    private String senderName;

    @Column(name = "is_self", nullable = false)
    private Boolean isSelf = false;

    @Column(name = "msg_type", nullable = false)
    private Integer msgType;

    @Column(name = "sub_type", nullable = false)
    private Integer subType = 0;

    @Column(name = "content", columnDefinition = "TEXT")
    private String content;

    @Column(name = "is_read", nullable = false)
    private Boolean isRead = false;

    @Column(name = "is_recommended", nullable = false)
    private Boolean isRecommended = false;

    @Column(name = "msg_time", nullable = false)
    private LocalDateTime msgTime;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getWechatSeq() {
        return wechatSeq;
    }

    public void setWechatSeq(Long wechatSeq) {
        this.wechatSeq = wechatSeq;
    }

    public Long getWechatMsgId() {
        return wechatMsgId;
    }

    public void setWechatMsgId(Long wechatMsgId) {
        this.wechatMsgId = wechatMsgId;
    }

    public Long getTalkerId() {
        return talkerId;
    }

    public void setTalkerId(Long talkerId) {
        this.talkerId = talkerId;
    }

    public String getTalkerWxid() {
        return talkerWxid;
    }

    public void setTalkerWxid(String talkerWxid) {
        this.talkerWxid = talkerWxid;
    }

    public Boolean getChatroom() {
        return isChatroom;
    }

    public void setChatroom(Boolean chatroom) {
        isChatroom = chatroom;
    }

    public String getSenderWxid() {
        return senderWxid;
    }

    public void setSenderWxid(String senderWxid) {
        this.senderWxid = senderWxid;
    }

    public String getSenderName() {
        return senderName;
    }

    public void setSenderName(String senderName) {
        this.senderName = senderName;
    }

    public Boolean getSelf() {
        return isSelf;
    }

    public void setSelf(Boolean self) {
        isSelf = self;
    }

    public Integer getMsgType() {
        return msgType;
    }

    public void setMsgType(Integer msgType) {
        this.msgType = msgType;
    }

    public Integer getSubType() {
        return subType;
    }

    public void setSubType(Integer subType) {
        this.subType = subType;
    }

    public String getContent() {
        return content;
    }

    public void setContent(String content) {
        this.content = content;
    }

    public Boolean getRead() {
        return isRead;
    }

    public void setRead(Boolean read) {
        isRead = read;
    }

    public Boolean getRecommended() {
        return isRecommended;
    }

    public void setRecommended(Boolean recommended) {
        isRecommended = recommended;
    }

    public LocalDateTime getMsgTime() {
        return msgTime;
    }

    public void setMsgTime(LocalDateTime msgTime) {
        this.msgTime = msgTime;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
