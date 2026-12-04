// Must be the first import: noble/ciphers and the sync engine need crypto.getRandomValues.
import * as ExpoCrypto from 'expo-crypto';

const g = globalThis as any;
if (!g.crypto) g.crypto = {};
if (!g.crypto.getRandomValues) g.crypto.getRandomValues = (a: any) => ExpoCrypto.getRandomValues(a);
if (!g.crypto.randomUUID) g.crypto.randomUUID = () => ExpoCrypto.randomUUID();
