import React from 'react';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { Text, View, StyleSheet } from 'react-native';
import { useTheme } from '../contexts/ThemeContext';

// Screens
import ShellsScreen from '../screens/ShellsScreen';
import FilesScreen from '../screens/FilesScreen';
import SettingsScreen from '../screens/SettingsScreen';

const Tab = createBottomTabNavigator();

// Tab 图标组件
function TabIcon({ icon, label, focused, theme }) {
  return (
    <View style={styles.tabItem}>
      <Text style={[styles.icon, { color: focused ? theme.colors.primary : theme.colors.textTertiary }]}>
        {icon}
      </Text>
      <Text style={[styles.label, { color: focused ? theme.colors.primary : theme.colors.textTertiary }]}>
        {label}
      </Text>
    </View>
  );
}

export default function MainTabs() {
  const { theme } = useTheme();

  return (
    <Tab.Navigator
      screenOptions={{
        headerShown: false,
        tabBarStyle: {
          backgroundColor: theme.colors.surface,
          borderTopColor: theme.colors.border,
          borderTopWidth: 1,
          paddingBottom: 8,
          paddingTop: 8,
          height: 64,
        },
        tabBarShowLabel: false,
      }}
    >
      <Tab.Screen
        name="Shells"
        component={ShellsScreen}
        options={{
          tabBarIcon: ({ focused }) => (
            <TabIcon
              icon="💻"
              label="Shells"
              focused={focused}
              theme={theme}
            />
          ),
        }}
      />
      <Tab.Screen
        name="Files"
        component={FilesScreen}
        options={{
          tabBarIcon: ({ focused }) => (
            <TabIcon
              icon="📁"
              label="文件"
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
              icon="⚙️"
              label="设置"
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
  icon: {
    fontSize: 24,
    marginBottom: 2,
  },
  label: {
    fontSize: 11,
  },
});
