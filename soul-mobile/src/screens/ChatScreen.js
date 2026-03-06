import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  FlatList,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
} from 'react-native';
import { useRoute, useNavigation } from '@react-navigation/native';
import Toast from 'react-native-toast-message';
import Markdown from 'react-native-markdown-display';
import { useTheme } from '../contexts/ThemeContext';
import { 
  sendChatMessage, 
  listChatMessages, 
  listChatSessions,
  createChatStream,
} from '../api/chat';
import { getShell } from '../api/shells';
import dayjs from 'dayjs';

// 消息气泡组件
function MessageBubble({ message, isUser, theme }) {
  const styles = createBubbleStyles(theme);
  
  return (
    <View style={[styles.container, isUser ? styles.userContainer : styles.assistantContainer]}>
      <View style={[styles.bubble, isUser ? styles.userBubble : styles.assistantBubble]}>
        {isUser ? (
          <Text style={styles.userText}>{message.content}</Text>
        ) : (
          <Markdown
            style={markdownStyles(theme)}
          >
            {message.content || ''}
          </Markdown>
        )}
      </View>
      <Text style={styles.time}>
        {dayjs(message.created_at).format('HH:mm')}
      </Text>
    </View>
  );
}

export default function ChatScreen() {
  const { theme } = useTheme();
  const route = useRoute();
  const navigation = useNavigation();
  const { shellId, shellName, shellType } = route.params || {};
  
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [shell, setShell] = useState(null);
  const [sessionKey, setSessionKey] = useState('default');
  
  const flatListRef = useRef(null);
  const streamCleanupRef = useRef(null);
  const streamingMessageRef = useRef('');

  // 加载 Shell 详情
  useEffect(() => {
    async function loadShell() {
      try {
        const data = await getShell(shellId);
        setShell(data);
      } catch (error) {
        console.log('Load shell error:', error);
      }
    }
    loadShell();
  }, [shellId]);

  // 加载历史消息
  useEffect(() => {
    async function loadMessages() {
      try {
        const sessions = await listChatSessions({ 
          instance_id: shellId,
          limit: 10,
        });
        
        if (sessions.length > 0) {
          // 使用最新的会话
          const latestSession = sessions[0];
          setSessionKey(latestSession.session_key);
          
          const messagesData = await listChatMessages({
            instance_id: shellId,
            session_key: latestSession.session_key,
            limit: 50,
          });
          
          // 转换消息格式
          const formattedMessages = messagesData.map(msg => ({
            id: msg.id,
            content: msg.content,
            role: msg.role,
            created_at: msg.created_at,
          }));
          
          setMessages(formattedMessages.reverse());
        }
      } catch (error) {
        console.log('Load messages error:', error);
      }
    }
    
    loadMessages();
  }, [shellId]);

  // 清理 SSE 连接
  useEffect(() => {
    return () => {
      if (streamCleanupRef.current) {
        streamCleanupRef.current();
      }
    };
  }, []);

  // 发送消息
  const handleSend = useCallback(async () => {
    if (!inputText.trim() || isStreaming) return;
    
    const userMessage = inputText.trim();
    setInputText('');
    
    // 添加用户消息到列表
    const newUserMessage = {
      id: `user-${Date.now()}`,
      content: userMessage,
      role: 'user',
      created_at: new Date().toISOString(),
    };
    
    setMessages(prev => [...prev, newUserMessage]);
    setIsLoading(true);
    streamingMessageRef.current = '';
    
    try {
      // 先发送消息请求
      await sendChatMessage({
        instance_id: shellId,
        message: userMessage,
        session_key: sessionKey,
      });
      
      // 创建流式连接
      setIsStreaming(true);
      
      // 添加一个空的助手消息用于流式显示
      const assistantMessageId = `assistant-${Date.now()}`;
      setMessages(prev => [...prev, {
        id: assistantMessageId,
        content: '',
        role: 'assistant',
        created_at: new Date().toISOString(),
      }]);
      
      streamCleanupRef.current = createChatStream(
        shellId,
        sessionKey,
        {
          onConnected: () => {
            setIsLoading(false);
          },
          onToken: (delta) => {
            streamingMessageRef.current += delta;
            setMessages(prev => {
              const newMessages = [...prev];
              const lastMessage = newMessages[newMessages.length - 1];
              if (lastMessage && lastMessage.role === 'assistant') {
                lastMessage.content = streamingMessageRef.current;
              }
              return newMessages;
            });
          },
          onMessage: (message) => {
            // 收到完整消息
            setMessages(prev => {
              const newMessages = [...prev];
              const lastMessage = newMessages[newMessages.length - 1];
              if (lastMessage && lastMessage.role === 'assistant') {
                lastMessage.content = message.content || streamingMessageRef.current;
                lastMessage.id = message.id || lastMessage.id;
              }
              return newMessages;
            });
            setIsStreaming(false);
          },
          onError: (error) => {
            console.log('Stream error:', error);
            setIsStreaming(false);
            setIsLoading(false);
            Toast.show({
              type: 'error',
              text1: '消息接收失败',
              text2: error,
            });
          },
          onReconnecting: (attempt) => {
            console.log(`Reconnecting... attempt ${attempt}`);
          },
        }
      );
      
    } catch (error) {
      setIsLoading(false);
      setIsStreaming(false);
      Toast.show({
        type: 'error',
        text1: '发送失败',
        text2: error.message || '请稍后重试',
      });
    }
  }, [inputText, shellId, sessionKey, isStreaming]);

  // 滚动到底部
  const scrollToBottom = () => {
    if (flatListRef.current && messages.length > 0) {
      flatListRef.current.scrollToEnd({ animated: true });
    }
  };

  // 消息变化时滚动到底部
  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const styles = createStyles(theme);

  // 渲染输入区域
  const renderInput = () => (
    <View style={styles.inputContainer}>
      <TextInput
        style={styles.input}
        value={inputText}
        onChangeText={setInputText}
        placeholder="输入消息..."
        placeholderTextColor={theme.colors.textTertiary}
        multiline
        maxLength={4000}
        editable={!isStreaming}
      />
      <TouchableOpacity
        style={[
          styles.sendButton,
          (!inputText.trim() || isStreaming) && styles.sendButtonDisabled,
        ]}
        onPress={handleSend}
        disabled={!inputText.trim() || isStreaming}
      >
        {isLoading ? (
          <ActivityIndicator size="small" color="#fff" />
        ) : (
          <Text style={styles.sendButtonText}>➤</Text>
        )}
      </TouchableOpacity>
    </View>
  );

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      style={styles.container}
      keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
    >
      {/* 顶部 Shell 信息 */}
      <View style={styles.header}>
        <Text style={styles.headerTitle}>{shellName || '聊天'}</Text>
        {shell && (
          <View style={styles.headerInfo}>
            <View style={[
              styles.statusIndicator,
              { backgroundColor: shell.bridge_connected ? '#10b981' : '#ef4444' }
            ]} />
            <Text style={styles.headerSubtitle}>
              {shell.bridge_connected ? '已连接' : '未连接'}
            </Text>
          </View>
        )}
      </View>

      {/* 消息列表 */}
      <FlatList
        ref={flatListRef}
        data={messages}
        keyExtractor={(item) => item.id}
        renderItem={({ item }) => (
          <MessageBubble
            message={item}
            isUser={item.role === 'user'}
            theme={theme}
          />
        )}
        contentContainerStyle={styles.messagesContainer}
        onContentSizeChange={scrollToBottom}
        onLayout={scrollToBottom}
      />

      {/* 输入区域 */}
      {renderInput()}
    </KeyboardAvoidingView>
  );
}

const createStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.background,
  },
  header: {
    backgroundColor: theme.colors.surface,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  headerTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  headerInfo: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: theme.spacing.xs,
  },
  statusIndicator: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: theme.spacing.xs,
  },
  headerSubtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
  },
  messagesContainer: {
    padding: theme.spacing.md,
  },
  inputContainer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    padding: theme.spacing.md,
    backgroundColor: theme.colors.surface,
    borderTopWidth: 1,
    borderTopColor: theme.colors.border,
  },
  input: {
    flex: 1,
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.lg,
    padding: theme.spacing.md,
    paddingTop: theme.spacing.md,
    maxHeight: 120,
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  sendButton: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: theme.colors.primary,
    justifyContent: 'center',
    alignItems: 'center',
    marginLeft: theme.spacing.md,
  },
  sendButtonDisabled: {
    backgroundColor: theme.colors.border,
  },
  sendButtonText: {
    color: '#fff',
    fontSize: 20,
    marginLeft: 2,
  },
});

const createBubbleStyles = (theme) => StyleSheet.create({
  container: {
    marginBottom: theme.spacing.md,
    maxWidth: '85%',
  },
  userContainer: {
    alignSelf: 'flex-end',
  },
  assistantContainer: {
    alignSelf: 'flex-start',
  },
  bubble: {
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.lg,
  },
  userBubble: {
    backgroundColor: theme.colors.primary,
    borderBottomRightRadius: theme.borderRadius.xs,
  },
  assistantBubble: {
    backgroundColor: theme.colors.surfaceVariant,
    borderBottomLeftRadius: theme.borderRadius.xs,
  },
  userText: {
    color: '#fff',
    fontSize: theme.typography.body.fontSize,
    lineHeight: 22,
  },
  time: {
    ...theme.typography.caption,
    color: theme.colors.textTertiary,
    marginTop: theme.spacing.xs,
    alignSelf: 'flex-end',
  },
});

const markdownStyles = (theme) => ({
  body: {
    color: theme.colors.text,
    fontSize: theme.typography.body.fontSize,
    lineHeight: 22,
  },
  heading1: {
    fontSize: 20,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  heading2: {
    fontSize: 18,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  heading3: {
    fontSize: 16,
    fontWeight: 'bold',
    marginVertical: theme.spacing.xs,
    color: theme.colors.text,
  },
  paragraph: {
    marginVertical: theme.spacing.xs,
    lineHeight: 22,
  },
  code_inline: {
    backgroundColor: theme.colors.surface,
    paddingHorizontal: 4,
    paddingVertical: 2,
    borderRadius: theme.borderRadius.xs,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
    fontSize: 14,
  },
  code_block: {
    backgroundColor: theme.colors.surface,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    marginVertical: theme.spacing.sm,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
  },
  fence: {
    backgroundColor: theme.colors.surface,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    marginVertical: theme.spacing.sm,
  },
  bullet_list: {
    marginLeft: theme.spacing.md,
  },
  ordered_list: {
    marginLeft: theme.spacing.md,
  },
  list_item: {
    marginVertical: theme.spacing.xs,
  },
});
