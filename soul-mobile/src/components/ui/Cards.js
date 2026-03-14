import React from 'react';
import { View, Text, StyleSheet } from 'react-native';

export function SurfaceCard({
  theme,
  children,
  style,
  contentStyle,
  elevated = false,
  padding = 'lg',
}) {
  const styles = createSurfaceCardStyles(theme);

  return (
    <View style={[
      styles.container,
      padding === 'md' && styles.paddingMd,
      padding === 'none' && styles.paddingNone,
      elevated && styles.elevated,
      style,
    ]}>
      <View style={contentStyle}>
        {children}
      </View>
    </View>
  );
}

export function SectionCard({
  title,
  subtitle,
  children,
  theme,
  style,
  contentStyle,
  padding,
}) {
  const styles = createSectionCardStyles(theme);

  return (
    <SurfaceCard theme={theme} style={style} padding={padding}>
      <View style={styles.header}>
        <Text style={styles.title}>{title}</Text>
        {subtitle ? (
          <Text style={styles.subtitle}>{subtitle}</Text>
        ) : null}
      </View>
      <View style={contentStyle || styles.content}>{children}</View>
    </SurfaceCard>
  );
}

export function MetricPill({
  label,
  value,
  theme,
  accentColor,
  style,
}) {
  const styles = createMetricPillStyles(theme);

  return (
    <View style={[styles.container, accentColor && { borderColor: `${accentColor}30` }, style]}>
      <Text style={styles.label}>{label}</Text>
      <Text style={[styles.value, accentColor && { color: accentColor }]} numberOfLines={1}>
        {value}
      </Text>
    </View>
  );
}

export function FeedbackCard({
  theme,
  children,
  style,
  padding,
}) {
  const styles = createFeedbackCardStyles(theme);

  return (
    <SurfaceCard theme={theme} style={[styles.container, style]} padding={padding}>
      <View style={styles.content}>{children}</View>
    </SurfaceCard>
  );
}

const createSurfaceCardStyles = (theme) => StyleSheet.create({
  container: {
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.xl,
    padding: theme.spacing.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  paddingMd: {
    padding: theme.spacing.md,
  },
  paddingNone: {
    padding: 0,
  },
  elevated: {
    shadowColor: '#0b2214',
    shadowOffset: { width: 0, height: 14 },
    shadowOpacity: theme.colors.background === '#ffffff' ? 0.08 : 0.24,
    shadowRadius: 24,
    elevation: 4,
  },
});

const createSectionCardStyles = (theme) => StyleSheet.create({
  header: {
    marginBottom: theme.spacing.md,
  },
  title: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
  },
  subtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    lineHeight: 18,
    marginTop: theme.spacing.xs,
  },
  content: {
    gap: theme.spacing.sm,
  },
});

const createMetricPillStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    paddingVertical: theme.spacing.sm,
    paddingHorizontal: theme.spacing.md,
    borderRadius: theme.borderRadius.lg,
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  label: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
  },
  value: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
    marginTop: 4,
  },
});

const createFeedbackCardStyles = (theme) => StyleSheet.create({
  container: {
    width: '100%',
    maxWidth: 360,
    alignSelf: 'center',
  },
  content: {
    alignItems: 'center',
  },
});
