'use strict';

/** Валидация скаляров в JS: bool или число (int/float), без NaN/Inf. */
function validateScalar(value, declaredType) {
  if (declaredType === 'bool') {
    return typeof value === 'boolean'
      ? { valid: true }
      : { valid: false, reason: `expected bool, got ${typeof value}` };
  }
  if (declaredType === 'int') {
    if (typeof value !== 'number' || !Number.isSafeInteger(value)) {
      return { valid: false, reason: `expected int, got ${typeof value}` };
    }
    return { valid: true };
  }
  if (declaredType === 'float') {
    if (typeof value !== 'number' || !Number.isFinite(value)) {
      return { valid: false, reason: 'expected finite float' };
    }
    return { valid: true };
  }
  return { valid: false, reason: `unsupported declared type: ${declaredType}` };
}

function encodeValue(value, declaredType) {
  if (declaredType === 'bool') return { valueNum: null, valueBool: value ? 1 : 0, valueType: 'bool' };
  if (declaredType === 'int') return { valueNum: value, valueBool: null, valueType: 'int' };
  return { valueNum: Number(value), valueBool: null, valueType: 'float' };
}

module.exports = { validateScalar, encodeValue };

if (require.main === module) {
  const examples = [
    [true, 'bool'], [1, 'bool'], [42, 'int'], [3.5, 'int'],
    [3.5, 'float'], [NaN, 'float'], ['42', 'int'], [null, 'float'],
  ];
  for (const [value, type] of examples) {
    const result = validateScalar(value, type);
    console.log(`${JSON.stringify(value)} (${type}) -> ${result.valid ? 'valid' : `invalid: ${result.reason}`}`);
  }
}
