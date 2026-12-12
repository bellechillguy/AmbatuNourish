/** G2: Batas perbandingan tercapai — ganti salah satu produk, tanpa error buntu. */
import React, { useEffect, useState } from 'react';

import { errorMessage } from '../../shared/api/errors';
import { AppText, Banner, BottomSheet, Button, RadioRow } from '../../shared/components';
import type { ComparisonColumn } from '../../shared/domain/types';
import { useCatalogLocal } from '../../shared/state/CatalogLocalProvider';
import { assessmentService } from '../../services/assessment';

export function CompareLimitSheet({
  visible,
  newProductId,
  newProductName,
  onClose,
  onReplaced,
}: {
  visible: boolean;
  newProductId: string;
  newProductName: string;
  onClose: () => void;
  onReplaced: () => void;
}) {
  const { compareIds, replaceInCompare } = useCatalogLocal();
  const [columns, setColumns] = useState<ComparisonColumn[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    let active = true;
    setError(null);
    void assessmentService.compare(compareIds).then((c) => {
      if (!active) return;
      setColumns(c);
      setSelected(c[0]?.productId ?? null);
    }).catch((err) => {
      if (!active) return;
      setColumns([]);
      setSelected(null);
      setError(errorMessage(err));
    });
    return () => { active = false; };
  }, [visible, compareIds]);

  return (
    <BottomSheet visible={visible} title="Perbandingan sudah penuh" onClose={onClose}>
      <AppText variant="subheadline" tone="secondary">
        Perbandingan memuat maksimal 3 produk. Pilih produk yang ingin diganti dengan “{newProductName}”.
      </AppText>
      {error ? <Banner type="offline" title="Produk belum dapat dimuat" message={error} /> : null}
      <>
        {columns.map((c) => (
          <RadioRow key={c.productId} label={c.name} selected={selected === c.productId} onPress={() => setSelected(c.productId)} />
        ))}
      </>
      <Button
        label="Ganti produk"
        disabled={!selected}
        onPress={() => {
          if (!selected) return;
          replaceInCompare(selected, newProductId);
          onReplaced();
        }}
      />
      <Button label="Batal" type="tertiary" onPress={onClose} />
    </BottomSheet>
  );
}
