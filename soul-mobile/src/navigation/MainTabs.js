import React from 'react';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { Text, View, StyleSheet } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useTheme } from '../contexts/ThemeContext';

import ShellsScreen from '../screens/ShellsScreen';
import SettingsScreen from '../screens/SettingsScreen';

const Tab = createBottomTabNavigator();

function TabIcon({ icon, label, focused, theme }) {
  return (
    <View style={styles.tabItem}>
      <View style={[
        styles.iconWrap,
        {
          backgroundColor: focused ? theme.colors.primarySoft : 'transparent',
          borderColor: focused ? `${theme.colors.primary}32` : 'transparent',
        },
      ]}>
        <Text style={[styles.icon, { color: focused ? theme.colors.primary : theme.colors.textTertiary }]}>
          {icon}
        </Text>
      </View>
      <Text style={[
        styles.label,
        { color: focused ? theme.colors.primary : theme.colors.textTertiary },
      ]}>
        {label}
      </Text>
    </View>
  );
}

export default function MainTabs() {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();

  return (
    <Tab.Navigator
      screenOptions={{
        headerShown: false,
        tabBarHideOnKeyboard: true,
        tabBarStyle: {
          backgroundColor: theme.colors.background,
          borderTopColor: 'transparent',
          borderTopWidth: 1,
          borderWidth: 1,
          borderColor: theme.colors.border,
          borderRadius: 24,
          marginHorizontal: 16,
          marginBottom: Math.max(insets.bottom, 12),
          paddingBottom: Math.max(insets.bottom, 10),
          paddingTop: 10,
          height: 72 + Math.max(insets.bottom - 4, 0),
          shadowColor: '#0b2214',
          shadowOffset: { width: 0, height: 12 },
          shadowOpacity: 0.08,
          shadowRadius: 24,
          elevation: 6,
        },
        tabBarShowLabel: false,
        tabBarItemStyle: {
          paddingVertical: 4,
        },
      }}
    >
      <Tab.Screen
        name="Shells"
        component={ShellsScreen}
        options={{
          tabBarIcon: ({ focused }) => (
            <TabIcon
              icon="💬"
              label="聊天"
              focused={focused}
              theme={theme}
            />
          ),
        }}
      />
      <Tab.Screen
        name="Settings"
        component={SettingsScreen}
        options={{
          tabBarIcon: ({ focused }) => (
            <TabIcon
              icon="👤"
              label="我的"
              focused={focused}
              theme={theme}
            />
          ),
        }}
      />
    </Tab.Navigator>
  );
}

const styles = StyleSheet.create({
  tabItem: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  iconWrap: {
    minWidth: 46,
    height: 34,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    paddingHorizontal: 10,
    marginBottom: 4,
  },
  icon: {
    fontSize: 18,
  },
  label: {
    fontSize: 11,
    fontWeight: '700',
  },
});
