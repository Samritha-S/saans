import en from './en.json';

type TranslationKey = keyof typeof en;

const dictionaries: Record<string, Record<string, string>> = {
  en,
};

export function t(key: TranslationKey, lang: string = 'en'): string {
  const dict = dictionaries[lang] ?? en;
  return dict[key] ?? en[key];
}
