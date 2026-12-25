'use client'

import { Eyebrow } from '@/components/ui/eyebrow'
import { Input } from '@/components/ui/input'
import { SegmentedControl, type SegmentOption } from '@/components/ui/segmented-control'
import type { TextFont } from '@/types'

interface ImageTextInputProps {
  value: string
  onChange: (value: string) => void
  font: TextFont
  onFontChange: (font: TextFont) => void
  disabled?: boolean
}

const MAX = 120

const FONTS: SegmentOption<TextFont>[] = [
  { value: 'ruqaa', label: 'رقعة', title: 'Ruqaa: handwritten' },
  { value: 'rakkas', label: 'ديكور', title: 'Decorative: poster style' },
  { value: 'lalezar', label: 'عريض', title: 'Bold: thick letters' },
  { value: 'tajawal', label: 'حديث', title: 'Modern: clean and simple' },
  { value: 'kufi', label: 'كوفي', title: 'Kufi: geometric' },
  { value: 'naskh', label: 'نسخ', title: 'Naskh: classic' },
]

export function ImageTextInput({
  value, onChange, font, onFontChange, disabled,
}: ImageTextInputProps) {
  return (
    <div className="flex flex-col gap-2">
      <Eyebrow>Text on image (optional)</Eyebrow>
      <Input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        dir="auto"
        maxLength={MAX}
        placeholder="خصم ٢٠٪ بمناسبة الافتتاح"
        aria-label="Text on image"
      />
      <SegmentedControl
        aria-label="Font style"
        value={font}
        onChange={onFontChange}
        options={FONTS}
        disabled={disabled}
        className="self-start"
      />
      <p className="text-[12px] text-muted-foreground">
        Written exactly as typed. Leave it out of the prompt.
      </p>
    </div>
  )
}
