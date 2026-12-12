/**
 * 14. Profil & Pengaturan — N1 profil, N2 ubah profil, N3 tampilan & aksesibilitas, N4 keluar.
 * Field identitas dari Identity & Access (PENDING); tidak menambah field tanpa persetujuan.
 */
import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useRef, useState } from 'react';
import { Pressable, StyleSheet, View, type TextInputInstance } from 'react-native';

import { useRootNav } from '../../app/navigation/types';
import { config } from '../../shared/api/config';
import { errorMessage, toAppError } from '../../shared/api/errors';
import {
  ActionBar,
  ActionLink,
  AppText,
  Banner,
  Button,
  Dialog,
  Icon,
  InfoNote,
  Screen,
  SectionHeader,
  Skeleton,
  SurfaceRadiusProvider,
  TextField,
  Toggle,
  TopAppBar,
  syncChip,
  useToast,
  type IconName,
} from '../../shared/components';
import { useConnectivity } from '../../shared/state/ConnectivityProvider';
import { useUiPrefs } from '../../shared/state/PreferencesUiProvider';
import { useSession } from '../../shared/state/SessionProvider';
import { useAsync } from '../../shared/state/useAsync';
import { useOfflineData } from '../../shared/sync/OfflineDataProvider';
import { MIN_TOUCH, colors, radius, spacing } from '../../shared/theme';
import { assessmentService } from '../../services/assessment';
import { consumptionService } from '../../services/consumption';
import { identityService } from '../../services/identity';
import { demoFlags } from '../../services/mealPlanning';
import { syncDemoFlags } from '../../services/sync';

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join('') || '?';

/* ------------------------------ N1 / N4 ------------------------------ */

export function ProfileScreen() {
  const nav = useRootNav();
  const toast = useToast();
  const { user, logout } = useSession();
  const { status, queueSize, syncNow, syncing } = useOfflineData();
  const { online } = useConnectivity();
  const prefs = useAsync(() => assessmentService.getPreferences(), []);
  const fitLink = useAsync(() => identityService.getAmbatufitStatus(), []);
  const [confirm, setConfirm] = useState(false);
  const activePrefs = (prefs.data ?? []).filter((p) => p.value != null || (p.ingredients?.length ?? 0) > 0).length;

  useFocusEffect(
    useCallback(() => {
      prefs.reload();
      fitLink.reload();
    }, [prefs.reload, fitLink.reload]),
  );

  const doLogout = async () => {
    setConfirm(false);
    try {
      await logout({ clearLocal: true });
    } catch (e) {
      toast({ message: errorMessage(e) });
    }
  };

  return (
    <Screen
      inTabs
      gap={spacing.xl}
      overlay={
        <Dialog
          visible={confirm}
          title="Keluar dari AmbatuNourish?"
          message={
            queueSize > 0
              ? `Masih ada ${queueSize} perubahan yang belum disinkronkan. Jika keluar sekarang, perubahan itu akan hilang dari perangkat ini.`
              : 'Anda perlu masuk lagi untuk melihat rencana dan catatan Anda.'
          }
          onDismiss={() => setConfirm(false)}
        >
          {queueSize > 0 ? (
            <>
              <Button
                label="Sinkronkan dulu"
                icon="refresh"
                loading={syncing}
                disabled={!online}
                onPress={async () => {
                  await syncNow();
                  setConfirm(false);
                  toast({ message: online ? 'Sinkronisasi dijalankan' : 'Masih offline' });
                }}
              />
              <Button label="Keluar tanpa sinkron" type="destructive" onPress={doLogout} />
            </>
          ) : (
            <Button label="Keluar" icon="logout" type="destructive" onPress={doLogout} />
          )}
          <Button label="Batal" type="tertiary" onPress={() => setConfirm(false)} />
        </Dialog>
      }
    >
      <AppText variant="largeTitle" accessibilityRole="header">
        Profil
      </AppText>
      <View style={styles.identity}>
        <View style={styles.avatar} accessible={false} importantForAccessibility="no-hide-descendants">
          <AppText variant="subheadlineEmphasized" tone="onBrand" maxFontSizeMultiplier={1.5}>{initials(user?.name ?? '')}</AppText>
        </View>
        <View style={styles.identityText}>
          <AppText variant="title2">{user?.name}</AppText>
          <AppText variant="footnote" tone="secondary">{user?.email}</AppText>
        </View>
        <ActionLink label="Ubah profil" onPress={() => nav.navigate('EditProfile')} />
      </View>

      <View style={styles.group}>
        <SectionHeader title="Preferensi dan data" variant="headline" />
        <View style={styles.card}>
          <SettingsRow
            icon="sliders"
            title="Profil Preferensi"
            subtitle={prefs.data ? `${activePrefs} preferensi aktif` : undefined}
            onPress={() => nav.navigate('Main', { screen: 'ProfileTab', params: { screen: 'Preferences' } })}
          />
          <SettingsRow
            icon="lock"
            title="Nutrition Plan"
            subtitle={fitLink.data?.linked ? 'Dari AmbatuFit, hanya baca' : 'Opsional · hubungkan AmbatuFit'}
            onPress={() => nav.navigate('NutritionPlan')}
          />
          <SettingsRow
            icon="user"
            title="Akun AmbatuFit"
            subtitle={fitLink.data?.linked ? (fitLink.data.email ?? 'Terhubung') : 'Belum terhubung (opsional)'}
            onPress={() => nav.navigate('AmbatufitLink')}
          />
          <SettingsRow icon="refresh" title="Status sinkronisasi" subtitle={syncChip[status]} last onPress={() => nav.navigate('SyncStatus')} />
        </View>
      </View>

      <View style={styles.group}>
        <SectionHeader title="Pengaturan" variant="headline" />
        <View style={styles.card}>
          <SettingsRow
            icon="eye"
            title="Tampilan & aksesibilitas"
            subtitle="Ukuran teks mengikuti perangkat"
            onPress={() => nav.navigate('AccessibilitySettings')}
          />
          <SettingsRow icon="info" title="Tentang AmbatuNourish" subtitle="Sumber data, batasan, dan privasi" onPress={() => nav.navigate('About')} />
          <SettingsRow icon="lock" title="Ubah kata sandi" subtitle="Perbarui kata sandi akun Anda" onPress={() => nav.navigate('ChangePassword')} />
          <Pressable
            onPress={() => setConfirm(true)}
            accessibilityRole="button"
            style={({ pressed }) => [styles.settingsRow, styles.settingsRowLast, pressed && styles.pressed]}
          >
            <Icon name="logout" size={20} color={colors.stateError} />
            <AppText variant="subheadlineEmphasized" tone="error" style={styles.flex}>Keluar</AppText>
          </Pressable>
        </View>
      </View>
    </Screen>
  );
}

function SettingsRow({
  icon,
  title,
  subtitle,
  last = false,
  onPress,
}: {
  icon: IconName;
  title: string;
  subtitle?: string;
  last?: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={[title, subtitle].filter(Boolean).join(', ')}
      style={({ pressed }) => [styles.settingsRow, last && styles.settingsRowLast, pressed && styles.pressed]}
    >
      <Icon name={icon} size={20} color={colors.labelSecondary} />
      <View style={styles.flex}>
        <AppText variant="subheadlineEmphasized">{title}</AppText>
        {subtitle ? <AppText variant="footnote" tone="secondary">{subtitle}</AppText> : null}
      </View>
      <Icon name="chev-right" size={18} color={colors.labelSecondary} />
    </Pressable>
  );
}

/* ------------------------------ N2 ------------------------------ */

export function EditProfileScreen() {
  const nav = useRootNav();
  const toast = useToast();
  const { user, updateProfile } = useSession();
  const [name, setName] = useState(user?.name ?? '');
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const save = async () => {
    if (!name.trim()) {
      setError('Nama wajib diisi.');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await updateProfile(name.trim());
      toast({ message: 'Profil disimpan' });
      nav.goBack();
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Screen
      gap={spacing.l}
      keyboard
      actionBar={
        <ActionBar>
          <Button label="Simpan" onPress={save} loading={saving} />
          <Button label="Ubah kata sandi" type="tertiary" onPress={() => nav.navigate('ChangePassword')} />
        </ActionBar>
      }
    >
      <TopAppBar leading="close" onLeading={() => nav.goBack()} title="Ubah profil" />
      {formError ? <Banner type="offline" title="Belum tersimpan" message={formError} /> : null}
      <TextField
        label="Nama"
        value={name}
        onChangeText={(t) => {
          setName(t);
          setError(null);
        }}
        error={error}
        autoFocus
        autoComplete="name"
      />
      <TextField label="Email" value={user?.email ?? ''} disabled helper="Email terdaftar di akun AmbatuNourish Anda." />
    </Screen>
  );
}

export function ChangePasswordScreen() {
  const nav = useRootNav();
  const toast = useToast();
  const { changePassword } = useSession();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showCurrent, setShowCurrent] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{ current?: string; next?: string; confirm?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const save = async () => {
    const nextErrors: { current?: string; next?: string; confirm?: string } = {};
    if (!currentPassword) nextErrors.current = 'Masukkan kata sandi saat ini.';
    if (newPassword.length < 6) nextErrors.next = 'Kata sandi baru minimal 6 karakter.';
    else if (newPassword === currentPassword) nextErrors.next = 'Kata sandi baru harus berbeda dari kata sandi saat ini.';
    if (confirmPassword !== newPassword) nextErrors.confirm = 'Konfirmasi kata sandi tidak cocok.';
    setFieldErrors(nextErrors);
    setFormError(null);
    if (Object.keys(nextErrors).length > 0) return;

    setSaving(true);
    try {
      await changePassword(currentPassword, newPassword);
      toast({ message: 'Kata sandi diperbarui' });
      nav.goBack();
    } catch (e) {
      const appErr = toAppError(e);
      if (appErr.kind === 'VALIDATION' && appErr.fieldErrors) {
        setFieldErrors({
          current: appErr.fieldErrors.currentPassword,
          next: appErr.fieldErrors.newPassword,
        });
      } else {
        setFormError(errorMessage(appErr));
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <Screen
      gap={spacing.l}
      keyboard
      actionBar={
        <ActionBar>
          <Button label="Simpan kata sandi" onPress={save} loading={saving} />
        </ActionBar>
      }
    >
      <TopAppBar leading="close" onLeading={() => nav.goBack()} title="Ubah kata sandi" />
      {formError ? <Banner type="offline" title="Belum tersimpan" message={formError} /> : null}
      <TextField
        label="Kata sandi saat ini"
        value={currentPassword}
        onChangeText={(t) => {
          setCurrentPassword(t);
          setFieldErrors((prev) => ({ ...prev, current: undefined }));
        }}
        error={fieldErrors.current}
        secureTextEntry={!showCurrent}
        autoComplete="current-password"
        textContentType="password"
        autoFocus
        trailingIcon={showCurrent ? 'eye-off' : 'eye'}
        trailingLabel={showCurrent ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
        onTrailingPress={() => setShowCurrent((s) => !s)}
      />
      <TextField
        label="Kata sandi baru"
        value={newPassword}
        onChangeText={(t) => {
          setNewPassword(t);
          setFieldErrors((prev) => ({ ...prev, next: undefined }));
        }}
        error={fieldErrors.next}
        secureTextEntry={!showNew}
        autoComplete="new-password"
        textContentType="newPassword"
        trailingIcon={showNew ? 'eye-off' : 'eye'}
        trailingLabel={showNew ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
        onTrailingPress={() => setShowNew((s) => !s)}
      />
      <TextField
        label="Ulangi kata sandi baru"
        value={confirmPassword}
        onChangeText={(t) => {
          setConfirmPassword(t);
          setFieldErrors((prev) => ({ ...prev, confirm: undefined }));
        }}
        error={fieldErrors.confirm}
        secureTextEntry={!showNew}
        autoComplete="new-password"
        textContentType="newPassword"
      />
    </Screen>
  );
}

export function AmbatufitLinkScreen() {
  const nav = useRootNav();
  const toast = useToast();
  const status = useAsync(() => identityService.getAmbatufitStatus(), []);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const passwordRef = useRef<TextInputInstance>(null);

  const link = async () => {
    const trimmed = email.trim();
    const errs: { email?: string; password?: string } = {};
    if (!trimmed) errs.email = 'Email AmbatuFit wajib diisi.';
    if (!password) errs.password = 'Kata sandi AmbatuFit wajib diisi.';
    setFieldErrors(errs);
    setFormError(null);
    if (errs.email || errs.password) return;

    setSubmitting(true);
    try {
      await identityService.linkAmbatufit(trimmed, password);
      toast({ message: 'Akun AmbatuFit terhubung' });
      nav.goBack();
    } catch (e) {
      const appErr = toAppError(e);
      if (appErr.kind === 'VALIDATION' && appErr.fieldErrors) {
        setFieldErrors({
          email: appErr.fieldErrors.email,
          password: appErr.fieldErrors.password,
        });
      } else {
        setFormError(errorMessage(appErr));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const unlink = async () => {
    setSubmitting(true);
    setFormError(null);
    try {
      await identityService.unlinkAmbatufit();
      toast({ message: 'Tautan AmbatuFit diputuskan' });
      status.reload();
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setSubmitting(false);
    }
  };

  const linked = status.data?.linked;

  return (
    <Screen
      gap={spacing.l}
      keyboard
      actionBar={
        status.loading || status.error ? undefined : linked ? (
          <ActionBar>
            <Button label="Putuskan tautan AmbatuFit" type="destructive" onPress={unlink} loading={submitting} />
          </ActionBar>
        ) : (
          <ActionBar>
            <Button label="Hubungkan AmbatuFit" onPress={link} loading={submitting} />
          </ActionBar>
        )
      }
    >
      <TopAppBar leading="close" onLeading={() => nav.goBack()} title="Akun AmbatuFit" />
      {status.loading ? (
        <Skeleton width="100%" height={140} />
      ) : status.error ? (
        <Banner
          type="offline"
          title="Status tautan belum dapat dimuat"
          message={errorMessage(status.error)}
          actionLabel="Coba lagi"
          onAction={status.reload}
        />
      ) : linked ? (
        <>
          {formError ? <Banner type="partnerUnavailable" title="Belum dapat diputuskan" message={formError} /> : null}
          <View style={styles.identity}>
            <View style={styles.avatar} accessible={false} importantForAccessibility="no-hide-descendants">
              <Icon name="cloud-check" size={24} color={colors.neutralWhite} />
            </View>
            <View style={styles.identityText}>
              <AppText variant="footnoteEmphasized" style={styles.brandText}>Terhubung</AppText>
              {status.data?.name ? <AppText variant="title2">{status.data.name}</AppText> : null}
              {status.data?.email ? <AppText variant="footnote" tone="secondary">{status.data.email}</AppText> : null}
            </View>
          </View>
          <InfoNote icon="info">
            Target Nutrition Plan, penawaran konsultasi ahli, dan sinkronisasi catatan makan ke AmbatuFit aktif untuk akun ini.
          </InfoNote>
        </>
      ) : (
        <>
          <InfoNote icon="info">
            Opsional. Hubungkan akun AmbatuFit Anda untuk menarik target Nutrition Plan dan menyinkronkan catatan konsumsi. Akun AmbatuNourish Anda tetap dapat dipakai penuh tanpa menghubungkan AmbatuFit.
          </InfoNote>
          {formError ? <Banner type="partnerUnavailable" title="Belum dapat terhubung" message={formError} /> : null}
          <TextField
            label="Email AmbatuFit"
            value={email}
            onChangeText={(t) => {
              setEmail(t);
              setFieldErrors((prev) => ({ ...prev, email: undefined }));
            }}
            error={fieldErrors.email}
            keyboardType="email-address"
            autoCapitalize="none"
            autoComplete="email"
            textContentType="emailAddress"
            returnKeyType="next"
            onSubmitEditing={() => passwordRef.current?.focus()}
            disabled={submitting}
          />
          <TextField
            ref={passwordRef}
            label="Kata sandi AmbatuFit"
            value={password}
            onChangeText={(t) => {
              setPassword(t);
              setFieldErrors((prev) => ({ ...prev, password: undefined }));
            }}
            error={fieldErrors.password}
            secureTextEntry={!showPassword}
            autoComplete="current-password"
            textContentType="password"
            returnKeyType="go"
            onSubmitEditing={link}
            trailingIcon={showPassword ? 'eye-off' : 'eye'}
            trailingLabel={showPassword ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
            onTrailingPress={() => setShowPassword((s) => !s)}
            disabled={submitting}
          />
        </>
      )}
    </Screen>
  );
}

/* ------------------------------ N3 ------------------------------ */

export function AccessibilitySettingsScreen() {
  const nav = useRootNav();
  const prefs = useUiPrefs();
  return (
    <Screen gap={spacing.s}>
      <TopAppBar onLeading={() => nav.goBack()} title="Tampilan & aksesibilitas" />
      <View style={styles.preview}>
        <AppText variant="footnoteEmphasized" tone="secondary">
          Ukuran teks
        </AppText>
        <AppText variant="title3">Gula 10,0 g per sajian</AppText>
        <AppText variant="footnote" tone="secondary">
          Mengikuti pengaturan ukuran teks di perangkat Anda. Ubah di Pengaturan perangkat.
        </AppText>
      </View>
      <ToggleRow
        title="Kurangi gerakan"
        subtitle={prefs.systemReduceMotion ? 'Aktif dari pengaturan perangkat.' : 'Matikan animasi saat berpindah layar.'}
        value={prefs.reduceMotion}
        onChange={(v) => prefs.set('reduceMotion', v)}
        disabled={prefs.systemReduceMotion}
      />
      <ToggleRow title="Getar saat barcode terbaca" value={prefs.hapticOnScan} onChange={(v) => prefs.set('hapticOnScan', v)} />
      <ToggleRow
        title="Garis bawah pada semua tautan"
        subtitle="Membantu membedakan tautan tanpa warna"
        value={prefs.underlineLinks}
        onChange={(v) => prefs.set('underlineLinks', v)}
      />
    </Screen>
  );
}

function ToggleRow({ title, subtitle, value, onChange, disabled }: {
  title: string;
  subtitle?: string;
  value: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <View style={styles.toggleRow}>
      <View style={styles.flex}>
        <AppText variant="body">{title}</AppText>
        {subtitle ? (
          <AppText variant="footnote" tone="secondary">
            {subtitle}
          </AppText>
        ) : null}
      </View>
      <Toggle value={value} onChange={onChange} label={title} disabled={disabled} />
    </View>
  );
}

/* ------------------------------ Tentang ------------------------------ */

export function AboutScreen() {
  const nav = useRootNav();
  const { simulateOffline, setSimulateOffline } = useConnectivity();
  const [, force] = useState(0);
  const toggleFlag = (fn: () => void) => {
    fn();
    force((x) => x + 1);
  };
  return (
    <Screen gap={spacing.m}>
      <TopAppBar onLeading={() => nav.goBack()} title="Tentang AmbatuNourish" />
      <InfoNote icon="info">
        AmbatuNourish membantu keputusan makan sehari-hari berdasarkan data gizi dan preferensi Anda. Aplikasi ini bukan alat diagnosis
        dan tidak memberikan saran medis.
      </InfoNote>
      <SectionHeader title="Sumber data" variant="headline" />
      <AppText variant="subheadline" tone="secondary">
        Data produk kemasan berasal dari Open Food Facts melalui katalog AmbatuNourish, dengan tanggal pembaruan dan kelengkapan
        data ditampilkan di setiap produk. Produk yang Anda tambahkan bersifat pribadi dan ditandai “Belum diverifikasi”.
      </AppText>
      <AppText variant="subheadline" tone="secondary">
        Nutrition Plan berasal dari Ambatufit (hanya baca). Data restoran berasal dari Ambatueat.
      </AppText>
      <SectionHeader title="Privasi" variant="headline" />
      <AppText variant="subheadline" tone="secondary">
        Kamera hanya membaca barcode dan gambar tidak disimpan. Lokasi dipakai sekali saat Anda mencari restoran. Catatan konsumsi
        adalah data pribadi Anda.
      </AppText>

      {config.useMock ? (
        <View style={styles.demo}>
          <SurfaceRadiusProvider radius={radius.surface} padding={spacing.l} borderWidth={1}>
            <AppText variant="headline">Mode demo (data contoh)</AppText>
          <AppText variant="footnote" tone="secondary">
            Aplikasi berjalan dengan fixture di perangkat karena kontrak API belum tersedia. Gunakan pengaturan ini untuk mencoba
            state di Figma.
          </AppText>
          <ToggleRow title="Simulasikan offline" subtitle="B3, D6, sinkronisasi tertunda" value={simulateOffline} onChange={setSimulateOffline} />
          <ToggleRow
            title="Ambatueat tidak tersedia"
            subtitle="M5"
            value={demoFlags.partnerDown}
            onChange={(v) => toggleFlag(() => (demoFlags.partnerDown = v))}
          />
          <ToggleRow
            title="Tidak ada restoran"
            subtitle="M4"
            value={demoFlags.emptyRestaurants}
            onChange={(v) => toggleFlag(() => (demoFlags.emptyRestaurants = v))}
          />
          <ToggleRow
            title="Konflik pada perubahan rencana berikutnya"
            subtitle="O2"
            value={syncDemoFlags.nextPlanConflict}
            onChange={(v) => toggleFlag(() => (syncDemoFlags.nextPlanConflict = v))}
          />
          <ToggleRow
            title="Gagal pada sinkronisasi berikutnya"
            subtitle="O1"
            value={syncDemoFlags.failNext}
            onChange={(v) => toggleFlag(() => (syncDemoFlags.failNext = v))}
          />
          <ToggleRow
            title="Tanpa target harian"
            subtitle="L2"
            value={!(consumptionService as unknown as { hasPlan?: boolean }).hasPlan}
            onChange={(v) => toggleFlag(() => ((consumptionService as unknown as { hasPlan: boolean }).hasPlan = !v))}
          />
          <AppText variant="caption1" tone="secondary">
            Akun demo: rani.pratiwi@email.com / demo12345. Barcode 8990001112223 = ditemukan, 8991234567890 = tidak ditemukan.
          </AppText>
          </SurfaceRadiusProvider>
        </View>
      ) : null}
      <AppText variant="caption1" tone="secondary">
        Versi 0.1.0
      </AppText>
    </Screen>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  brandText: { color: colors.brandGreen },
  identity: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.m,
    padding: spacing.l, borderRadius: radius.verdict, backgroundColor: colors.neutralGreenGray },
  identityText: { flexGrow: 1, flexShrink: 1, flexBasis: 140, gap: spacing.xxs },
  avatar: { width: 50, height: 50, borderRadius: 25, backgroundColor: colors.brandGreen,
    alignItems: 'center', justifyContent: 'center' },
  pressed: { backgroundColor: colors.neutralYellowGray },
  settingsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.m,
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: colors.labelQuaternary,
    minHeight: MIN_TOUCH,
  },
  settingsRowLast: { borderBottomWidth: 0 },
  group: { gap: spacing.xs },
  card: {
    backgroundColor: colors.neutralWhite,
    borderRadius: radius.verdict,
    paddingHorizontal: spacing.l,
    paddingVertical: spacing.xs,
  },
  preview: { backgroundColor: colors.neutralYellowGray, borderRadius: radius.surface, padding: spacing.l, gap: 6 },
  toggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.m,
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: colors.labelQuaternary,
  },
  demo: { gap: spacing.s, padding: spacing.l, borderRadius: radius.surface, borderWidth: 1, borderStyle: 'dashed', borderColor: colors.labelSecondary },
});
