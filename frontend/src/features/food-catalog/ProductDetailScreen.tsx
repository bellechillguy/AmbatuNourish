/**
 * D4 detail lengkap (Open Food Facts) · D5 tidak lengkap & cache · E4 produk buatan saya.
 * Membuka F1 (pilih porsi) → F2/F3/F4, dan G2 bila baki perbandingan penuh.
 */
import React, { useEffect, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { useRootNav } from '../../app/navigation/types';
import { errorMessage, toAppError } from '../../shared/api/errors';
import {
  ActionBar,
  AppText,
  Banner,
  BottomSheet,
  Button,
  Divider,
  FilterChip,
  Icon,
  NutrientRow,
  Screen,
  Skeleton,
  StatusChip,
  TextField,
  Tile,
  TopAppBar,
  completenessChip,
  useToast,
} from '../../shared/components';
import { basisUnit, scaleValue } from '../../shared/domain/nutrients';
import type { GenericPreset, Product } from '../../shared/domain/types';
import { useCatalogLocal } from '../../shared/state/CatalogLocalProvider';
import { colors, radius, spacing } from '../../shared/theme';
import { ageLabel } from '../../shared/utils/date';
import { catalogService } from '../../services/catalog';
import { CompareLimitSheet } from '../nutritional-assessment/CompareLimitSheet';
import { PortionSheet } from '../nutritional-assessment/PortionSheet';
import { NutritionTable, ProvenanceLine, otherNutrients, sizeLine } from './components';

export function ProductDetailScreen({ route }: { route: { params: { productId: string; scannedBarcode?: string } } }) {
  const nav = useRootNav();
  const toast = useToast();
  const local = useCatalogLocal();
  const { productId } = route.params;
  const [product, setProduct] = useState<Product | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [portionOpen, setPortionOpen] = useState(false);
  const [limitOpen, setLimitOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [estimating, setEstimating] = useState(false);
  const [presetsOpen, setPresetsOpen] = useState(false);
  const [presets, setPresets] = useState<GenericPreset[]>([]);
  const [customQuery, setCustomQuery] = useState('');

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const p = await catalogService.getProduct(productId);
        if (cancelled) return;
        setProduct(p);
        local.rememberProduct(p);
      } catch (e) {
        if (cancelled) return;
        const cached = local.cachedProduct(productId);
        if (cached) setProduct(cached);
        else setError(errorMessage(e));
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [productId]);

  const refresh = async () => {
    if (!product) return;
    setRefreshing(true);
    try {
      const p = await catalogService.refresh(product.id);
      setProduct(p);
      local.rememberProduct(p);
    } catch (e) {
      toast({ message: toAppError(e).kind === 'OFFLINE' ? 'Masih offline. Coba lagi saat terhubung.' : errorMessage(e) });
    } finally {
      setRefreshing(false);
    }
  };

  const addToCompare = () => {
    if (!product) return;
    const res = local.addToCompare(product.id);
    if (res === 'LIMIT') setLimitOpen(true);
    else
      toast({
        message: res === 'EXISTS' ? 'Sudah ada di perbandingan' : 'Ditambahkan ke perbandingan',
        actionLabel: 'Lihat',
        onAction: () => nav.navigate('Main', { screen: 'ProductTab', params: { screen: 'Compare' } }),
      });
  };

  const fillWithGeneric = async (presetId?: string, overrideQuery?: string) => {
    if (!product || estimating) return;
    const query = overrideQuery?.trim() || product.name;
    setEstimating(true);
    try {
      const estimated = await catalogService.estimateGeneric({
        productId: product.id,
        query,
        presetId,
        barcode: product.barcode,
      });
      setPresetsOpen(false);
      setCustomQuery('');
      local.rememberProduct(estimated);
      nav.replace('ProductDetail', { productId: estimated.id, scannedBarcode: product.barcode });
    } catch (e) {
      const err = toAppError(e);
      if (err.kind === 'NOT_FOUND' && !presetId && !overrideQuery) {
        const list = presets.length ? presets : await catalogService.listGenericPresets().catch(() => []);
        setPresets(list);
        setPresetsOpen(true);
      } else {
        toast({
          message: err.kind === 'NOT_FOUND' && overrideQuery
            ? `Belum ada produk sejenis untuk "${overrideQuery.trim()}". Coba kata kunci lain atau isi dari kemasan.`
            : errorMessage(err),
        });
      }
    } finally {
      setEstimating(false);
    }
  };

  if (!product) {
    return (
      <Screen gap={14}>
        <TopAppBar onLeading={() => nav.goBack()} />
        {error ? (
          <Banner type="offline" title="Produk tidak dapat dimuat" message={error} />
        ) : (
          <View style={{ gap: spacing.l }} accessibilityLabel="Memuat produk">
            <Skeleton width="70%" height={28} />
            <Skeleton width="40%" height={18} />
            <Skeleton width="100%" height={200} />
          </View>
        )}
      </Screen>
    );
  }

  const user = product.source === 'USER_ENTERED';
  const generic = product.source === 'GENERIC_ESTIMATE';
  const scannedBarcode = route.params.scannedBarcode ?? product.genericEstimate?.scannedBarcode;
  const logSource = user ? 'MANUAL' : 'SEARCH';
  const unit = basisUnit(product.basis);
  const extra = otherNutrients(product);
  const hasBasis = product.basisKnown !== false;

  return (
    <Screen
      gap={14}
      actionBar={
        <ActionBar>
          <Button label="Nilai untuk porsi saya" disabled={!hasBasis} onPress={() => setPortionOpen(true)} />
          <Button
            label="Catat konsumsi"
            disabled={!hasBasis}
            icon="plus"
            type="secondary"
            onPress={() => nav.navigate('LogForm', { source: logSource, productId: product.id })}
          />
        </ActionBar>
      }
      overlay={
        <>
          <PortionSheet
            visible={portionOpen}
            onClose={() => setPortionOpen(false)}
            basis={product.basis}
            serving={product.serving}
            onSubmit={(quantity) => {
              setPortionOpen(false);
              nav.navigate('AssessmentResult', { productId: product.id, quantity, unit });
            }}
          />
          <CompareLimitSheet
            visible={limitOpen}
            newProductId={product.id}
            newProductName={product.name}
            onClose={() => setLimitOpen(false)}
            onReplaced={() => {
              setLimitOpen(false);
              nav.navigate('Main', { screen: 'ProductTab', params: { screen: 'Compare' } });
            }}
          />
          <BottomSheet
            visible={presetsOpen}
            title="Pilih kategori generik"
            onClose={() => {
              setPresetsOpen(false);
              setCustomQuery('');
            }}
          >
            <AppText variant="subheadline" tone="secondary">
              Pilih kategori yang paling mendekati {product.name} untuk mengisi nilai gizi yang masih kosong.
            </AppText>
            <View style={styles.presetChips}>
              {presets.map((preset) => (
                <FilterChip
                  key={preset.id}
                  label={preset.name}
                  onPress={() => void fillWithGeneric(preset.id)}
                />
              ))}
            </View>
            <View style={styles.customSearch}>
              <TextField
                label="Atau cari jenis produk lain"
                value={customQuery}
                onChangeText={setCustomQuery}
                placeholder="Contoh: saus sambal, keju, sarden"
                returnKeyType="search"
                onSubmitEditing={() => {
                  if (customQuery.trim()) void fillWithGeneric(undefined, customQuery);
                }}
              />
              <Button
                label={estimating ? 'Mencari perkiraan…' : 'Cari perkiraan sejenis'}
                type="secondary"
                disabled={!customQuery.trim() || estimating}
                onPress={() => void fillWithGeneric(undefined, customQuery)}
              />
            </View>
            <Divider />
            <Button
              label="Isi manual dari kemasan"
              type="tertiary"
              onPress={() => {
                setPresetsOpen(false);
                nav.navigate('ManualProductForm', {
                  barcode: scannedBarcode,
                  prefill: {
                    name: product.name,
                    brand: product.brand,
                    basis: product.basis,
                    serving: product.serving,
                    nutrientsPer100: product.nutrientsPer100,
                  },
                });
              }}
            />
          </BottomSheet>
        </>
      }
    >
      <TopAppBar
        onLeading={() => nav.goBack()}
        actions={[
          ...(user ? [{ icon: 'edit' as const, label: 'Ubah produk', onPress: () => nav.navigate('ManualProductForm', { productId: product.id }) }] : []),
          ...(hasBasis ? [{ icon: 'compare' as const, label: 'Tambahkan ke perbandingan', onPress: addToCompare }] : []),
          ...(!user && hasBasis ? [{ icon: 'heart' as const, label: 'Simpan sebagai favorit', onPress: () => nav.navigate('FavoriteEdit', { productId: product.id }) }] : []),
        ]}
      />

      {product.isStale ? (
        <Banner
          type="stale"
          title="Data mungkin belum terbaru"
          message={`Terakhir diperbarui ${product.fetchedAt ? ageLabel(product.fetchedAt) : 'sebelumnya'}. Hubungkan internet untuk memeriksa versi terbaru.`}
          actionLabel={refreshing ? 'Memperbarui…' : 'Perbarui'}
          onAction={refresh}
        />
      ) : null}

      <View style={{ gap: 10 }}>
        <View style={styles.headerRow}>
          <Tile tone={user ? 'user' : 'neutral'} />
          <View style={styles.flex}>
            <AppText variant="title2" accessibilityRole="header">
              {product.name}
            </AppText>
            <AppText variant="subheadline" tone="secondary">
              {sizeLine(product)}
            </AppText>
          </View>
        </View>
        <View style={styles.chips}>
          {generic ? <StatusChip status="Perkiraan generik" /> : null}
          {product.verification === 'UNVERIFIED' ? <StatusChip status="Belum diverifikasi" /> : null}
          <StatusChip status={completenessChip[product.completeness]} />
        </View>
        <ProvenanceLine product={product} />
      </View>

      {generic ? (
        <Banner
          type="info"
          title="Nilai gizi merupakan perkiraan kategori"
          message={
            scannedBarcode
              ? `Anda bisa langsung menilai porsi atau mencatat konsumsi, atau menyimpan perkiraan ini ke produk pribadi untuk barcode ${scannedBarcode}.`
              : 'Anda bisa langsung menilai porsi atau mencatat konsumsi, atau menyimpan dan menyesuaikan nilainya ke produk pribadi.'
          }
          actionLabel="Simpan ke produk saya"
          onAction={() =>
            nav.navigate('ManualProductForm', {
              prefill: {
                name: product.name.replace(/\s*\(perkiraan generik\)$/i, ''),
                barcode: scannedBarcode,
                basis: product.basis,
                serving: product.serving,
                nutrientsPer100: product.nutrientsPer100,
              },
            })
          }
        />
      ) : product.completeness !== 'COMPLETE' ? (
        <Banner
          type="info"
          title={product.completeness === 'INSUFFICIENT' ? 'Nilai gizi belum tersedia' : 'Sebagian nilai gizi belum tersedia'}
          message={
            hasBasis
              ? 'Anda dapat mengisi nilai gizi yang kosong dengan perkiraan generik dari rata-rata produk sejenis.'
              : 'Satuan dan nilai gizi belum tersedia. Anda dapat melengkapi dengan perkiraan generik atau menambahkan data dari kemasan.'
          }
          actionLabel={estimating ? 'Menghitung perkiraan…' : 'Lengkapi dengan perkiraan generik'}
          onAction={() => void fillWithGeneric()}
        />
      ) : null}

      {hasBasis ? (
        <View style={styles.surfaceCard}>
          <NutritionTable product={product} />
        </View>
      ) : product.completeness === 'COMPLETE' ? (
        <Banner type="info" title="Satuan data gizi belum tersedia" message="Anda dapat menambahkan produk sendiri dari informasi pada kemasan." />
      ) : null}

      <View style={styles.disclosureCard}>
        <Pressable
          onPress={() => setExpanded((e) => !e)}
          accessibilityRole="button"
          accessibilityState={{ expanded }}
          style={({ pressed }) => [styles.disclosure, pressed && styles.disclosurePressed]}
        >
          <AppText variant="headline" style={styles.flex}>
            Komposisi & alergen
          </AppText>
          <View style={{ transform: [{ rotate: expanded ? '180deg' : '0deg' }] }}>
            <Icon name="chev-down" size={20} />
          </View>
        </Pressable>
        {expanded ? (
          <View style={styles.disclosureBody}>
            {product.ingredientsText ? (
              <AppText variant="subheadline">{product.ingredientsText}</AppText>
            ) : (
              <AppText variant="subheadlineItalic" tone="secondary">
                Komposisi tidak tersedia
              </AppText>
            )}
            <AppText variant="footnote" tone="secondary">
              Alergen: {product.allergens && product.allergens.length ? product.allergens.join(', ') : 'tidak tercantum di sumber'}
            </AppText>
            {extra.map((k) => (
              <NutrientRow
                key={k}
                nutrient={k}
                valueA={product.nutrientsPer100[k]}
                valueB={product.serving ? scaleValue(product.nutrientsPer100[k], product.serving.quantity) : undefined}
                hasB={!!product.serving}
                basisA={`per 100 ${unit === 'g' ? 'gram' : 'mililiter'}`}
              />
            ))}
          </View>
        ) : null}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  headerRow: { flexDirection: 'row', gap: spacing.m, alignItems: 'flex-start' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  presetChips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.s },
  customSearch: { gap: spacing.s },
  surfaceCard: {
    backgroundColor: colors.neutralWhite,
    borderRadius: radius.verdict,
    paddingHorizontal: spacing.l,
    paddingVertical: spacing.m,
  },
  disclosureCard: {
    backgroundColor: colors.neutralWhite,
    borderRadius: radius.verdict,
    overflow: 'hidden',
  },
  disclosure: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.s,
    paddingHorizontal: spacing.l,
    paddingVertical: spacing.m,
    minHeight: 52,
  },
  disclosurePressed: { backgroundColor: colors.neutralYellowGray },
  disclosureBody: {
    gap: spacing.s,
    paddingHorizontal: spacing.l,
    paddingBottom: spacing.l,
  },
});
