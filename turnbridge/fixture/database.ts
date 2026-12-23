import { vi } from 'vitest';

export const Prisma = {
  sql(strings: TemplateStringsArray, ...values: unknown[]) {
    return { strings, values };
  },
};

export const prisma = {
  player: {
    findUnique: vi.fn(),
  },
  turnBank: {
    findUnique: vi.fn(),
    updateMany: vi.fn(),
  },
};
