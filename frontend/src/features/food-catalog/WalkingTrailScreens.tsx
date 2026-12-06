import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import React, { useState } from 'react';
import { Keyboard, Linking, View } from 'react-native';

import type { ProductStackParamList } from '../../app/navigation/types';
import { walkingTrailsService } from '../../services/walkingTrails';
import { errorMessage } from '../../shared/api/errors';
import { ActionLink, AppText, Banner, Button, ListRow, Screen, SectionHeader, Skeleton, TopAppBar } from '../../shared/components';
import { useAsync } from '../../shared/state/useAsync';
import { spacing } from '../../shared/theme';
import { formatNumber } from '../../shared/utils/format';
import { SearchField } from './components';

export function WalkingTrailsScreen({ navigation }: NativeStackScreenProps<ProductStackParamList, 'WalkingTrails'>) {
  const [input, setInput] = useState('');
  const [area, setArea] = useState('');
  const result = useAsync(() => walkingTrailsService.search(area), [area]);
  const search = () => {
    Keyboard.dismiss();
    const next = input.trim();
    if (next === area) {
      void result.reload();
      return;
    }
    result.setData(undefined);
    setArea(next);
  };

  return (
    <Screen inTabs keyboard gradientHeader={<TopAppBar title="Jalur Kuliner" onLeading={() => navigation.goBack()} />}>
      <View style={{ gap: spacing.s }}>
        <SearchField placeholder="Cari area, misalnya Yogyakarta" value={input} maxLength={100}
          onChangeText={setInput} onSubmitEditing={search} />
        <Button label="Cari area" type="secondary" onPress={search} />
      </View>
      {result.loading ? <Skeleton width="100%" height={104} /> : result.error ? (
        <Banner type="partnerUnavailable" title="Jalur AmbatuEat belum bisa dimuat"
          message={errorMessage(result.error)} actionLabel="Coba lagi" onAction={result.reload} />
      ) : result.data?.length ? (
        <View>
          <SectionHeader title="Jalur dari AmbatuEat" />
          {result.data.map((trail) => (
            <ListRow key={trail.id} title={trail.title}
              subtitle={`${trail.area} · ${formatNumber(trail.distanceM)} m · ${trail.stops.length} titik singgah`}
              onPress={() => navigation.navigate('WalkingTrailDetail', { id: trail.id })} />
          ))}
        </View>
      ) : <AppText tone="secondary">Belum ada jalur kuliner di area ini.</AppText>}
    </Screen>
  );
}

export function WalkingTrailDetailScreen({ navigation, route }: NativeStackScreenProps<ProductStackParamList, 'WalkingTrailDetail'>) {
  const result = useAsync(() => walkingTrailsService.detail(route.params.id), [route.params.id]);
  const [mapError, setMapError] = useState(false);
  const trail = result.data;

  const openMap = async (latitude: number, longitude: number) => {
    setMapError(false);
    try {
      await Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}`);
    } catch {
      setMapError(true);
    }
  };

  return (
    <Screen inTabs gradientHeader={<TopAppBar title="Detail Jalur" onLeading={() => navigation.goBack()} />}>
      {result.loading ? <Skeleton width="100%" height={104} /> : result.error ? (
        <Banner type="partnerUnavailable" title="Detail jalur belum bisa dimuat"
          message={errorMessage(result.error)} actionLabel="Coba lagi" onAction={result.reload} />
      ) : trail && (
        <>
          <AppText variant="title1" accessibilityRole="header">{trail.title}</AppText>
          <AppText tone="secondary">{trail.area} · {formatNumber(trail.distanceM)} m · AmbatuEat</AppText>
          {mapError ? <Banner type="info" title="Peta belum bisa dibuka" message="Coba buka titik singgah lagi." /> : null}
          <SectionHeader title="Urutan titik singgah" />
          {trail.stops.map((stop, index) => (
            <View key={`${stop.id}:${index}`} style={{ gap: spacing.s }}>
              <AppText variant="headline">{index + 1}. {stop.placeName}</AppText>
              <ActionLink label="Lihat lokasi di peta" onPress={() => void openMap(stop.latitude, stop.longitude)} />
              {stop.foodIds.length ? stop.foodIds.map((id, foodIndex) => (
                <ListRow key={`${id}:${foodIndex}`} title={`Pilihan makanan ${foodIndex + 1}`}
                  subtitle="Lihat cerita, porsi, dan informasi gizi"
                  onPress={() => navigation.navigate('RegionalFoodDetail', { id })} />
              )) : <AppText tone="secondary">Informasi makanan di titik ini belum tersedia.</AppText>}
            </View>
          ))}
        </>
      )}
    </Screen>
  );
}
