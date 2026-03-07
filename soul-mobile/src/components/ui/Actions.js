import React from 'react';
import {
  ActivityIndicator,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

function getVariantColors(theme, variant) {
  switch (variant) {
    case 'primary':
      return {
        backgroundColor: theme.colors.primary,
        borderColor: theme.colors.primary,
        textColor: '#ffffff',
      };
    case 'danger':
      return {
        backgroundColor: `${theme.colors.error}16`,
        borderColor: `${theme.colors.error}26`,
        textColor: theme.colors.error,
      };
    case 'ghost':
      return {
        backgroundColor: 'transparent',
        borderColor: theme.colors.border,
        textColor: theme.colors.text,
      };
    default:
      return {
        backgroundColor: theme.colors.surfaceVariant,
        borderColor: theme.colors.border,
        textColor: theme.colors.text,
      };
  }
}

export function QuickAction({
  icon,
  title,
  subtitle,
  onPress,
  theme,
  disabled = false,
  style,
  accentColor,
  testID,
}) {
  const styles = createQuickActionStyles(theme);
  const resolvedAccentColor = accentColor || theme.colors.primary;

  return (
    <TouchableOpacity
      testID={testID}
      style={[styles.container, style, disabled && styles.disabled]}
      onPress={onPress}
      activeOpacity={0.82}
      disabled={disabled}
    >
      <View style={[styles.iconWrap, { backgroundColor: `${resolvedAccentColor}14` }]}>
        <Text style={styles.icon}>{icon}</Text>
      </View>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.subtitle}>{subtitle}</Text>
    </TouchableOpacity>
  );
}

export function ActionRow({
  icon,
  title,
  subtitle,
  onPress,
  theme,
  isDanger = false,
  disabled = false,
  style,
  accessory,
  testID,
}) {
  const styles = createActionRowStyles(theme);
  const accentColor = isDanger ? theme.colors.error : theme.colors.primary;

  return (
    <TouchableOpacity
      testID={testID}
      style={[styles.container, style, disabled && styles.disabled]}
      onPress={onPress}
      activeOpacity={0.78}
      disabled={disabled}
    >
      <View style={[styles.iconWrap, { backgroundColor: `${accentColor}14` }]}>
        <Text style={styles.icon}>{icon}</Text>
      </View>
      <View style={styles.copy}>
        <Text style={[styles.title, isDanger && { color: theme.colors.error }]}>{title}</Text>
        {subtitle ? (
          <Text style={styles.subtitle}>{subtitle}</Text>
        ) : null}
      </View>
      {accessory || <Text style={styles.arrow}>›</Text>}
    </TouchableOpacity>
  );
}

export function StatusBadge({
  label,
  theme,
  color,
  icon,
  showDot,
  style,
  textStyle,
}) {
  const styles = createStatusBadgeStyles(theme);
  const resolvedShowDot = typeof showDot === 'boolean' ? showDot : Boolean(color);
  const resolvedColor = color || theme.colors.textSecondary;
  const backgroundColor = color ? `${color}14` : theme.colors.surfaceVariant;
  const borderColor = color ? `${color}26` : theme.colors.border;
  const labelColor = color || theme.colors.textSecondary;

  return (
    <View style={[styles.container, { backgroundColor, borderColor }, style]}>
      {resolvedShowDot ? (
        <View style={[styles.dot, { backgroundColor: resolvedColor }]} />
      ) : icon ? (
        <Text style={styles.icon}>{icon}</Text>
      ) : null}
      <Text style={[styles.label, { color: labelColor }, textStyle]} numberOfLines={1}>
        {label}
      </Text>
    </View>
  );
}

export function PillButton({
  label,
  icon,
  onPress,
  theme,
  disabled = false,
  loading = false,
  variant = 'surface',
  size = 'md',
  fullWidth = false,
  style,
  labelStyle,
}) {
  const styles = createPillButtonStyles(theme);
  const colors = getVariantColors(theme, variant);

  return (
    <TouchableOpacity
      style={[
        styles.container,
        size === 'sm' && styles.containerSm,
        fullWidth && styles.fullWidth,
        {
          backgroundColor: colors.backgroundColor,
          borderColor: colors.borderColor,
        },
        style,
        disabled && styles.disabled,
      ]}
      onPress={onPress}
      activeOpacity={0.82}
      disabled={disabled || loading}
    >
      {loading ? (
        <ActivityIndicator
          size="small"
          color={colors.textColor}
          style={label ? styles.loadingWithLabel : undefined}
        />
      ) : null}
      {!loading && icon ? <Text style={styles.icon}>{icon}</Text> : null}
      {label ? (
        <Text style={[styles.label, { color: colors.textColor }, labelStyle]}>
          {label}
        </Text>
      ) : null}
    </TouchableOpacity>
  );
}

export function IconButton({
  icon,
  onPress,
  theme,
  disabled = false,
  variant = 'surface',
  size = 40,
  style,
  iconStyle,
}) {
  const styles = createIconButtonStyles(theme);
  const colors = getVariantColors(theme, variant);

  return (
    <TouchableOpacity
      style={[
        styles.container,
        {
          width: size,
          height: size,
          borderRadius: size / 2,
          backgroundColor: colors.backgroundColor,
          borderColor: colors.borderColor,
        },
        style,
        disabled && styles.disabled,
      ]}
      onPress={onPress}
      activeOpacity={0.82}
      disabled={disabled}
    >
      <Text style={[styles.icon, { color: colors.textColor }, iconStyle]}>{icon}</Text>
    </TouchableOpacity>
  );
}

const createQuickActionStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    minHeight: 128,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.lg,
    backgroundColor: theme.colors.background,
    borderWidth: 1,
    borderColor: theme.colors.border,
    marginRight: theme.spacing.sm,
  },
  disabled: {
    opacity: 0.6,
  },
  iconWrap: {
    width: 40,
    height: 40,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
  },
  icon: {
    fontSize: 18,
  },
  title: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
    marginTop: theme.spacing.md,
  },
  subtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
    lineHeight: 18,
  },
});

const createActionRowStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: theme.spacing.sm,
  },
  disabled: {
    opacity: 0.6,
  },
  iconWrap: {
    width: 38,
    height: 38,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: theme.spacing.md,
  },
  icon: {
    fontSize: 16,
  },
  copy: {
    flex: 1,
    minWidth: 0,
  },
  title: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  subtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
    lineHeight: 18,
  },
  arrow: {
    fontSize: 18,
    color: theme.colors.textTertiary,
    marginLeft: theme.spacing.sm,
  },
});

const createStatusBadgeStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 6,
    borderRadius: 999,
    borderWidth: 1,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    marginRight: 6,
  },
  icon: {
    fontSize: 12,
    marginRight: 6,
  },
  label: {
    ...theme.typography.caption,
    fontWeight: '700',
    flexShrink: 1,
  },
});

const createPillButtonStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 40,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: 999,
    borderWidth: 1,
  },
  containerSm: {
    minHeight: 34,
    paddingHorizontal: theme.spacing.sm + 2,
    paddingVertical: 6,
  },
  fullWidth: {
    flex: 1,
  },
  disabled: {
    opacity: 0.55,
  },
  icon: {
    fontSize: 14,
    marginRight: 6,
  },
  label: {
    ...theme.typography.bodySmall,
    fontWeight: '700',
  },
  loadingWithLabel: {
    marginRight: 8,
  },
});

const createIconButtonStyles = (theme) => StyleSheet.create({
  container: {
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
  },
  disabled: {
    opacity: 0.55,
  },
  icon: {
    fontSize: 20,
    lineHeight: 20,
  },
});
