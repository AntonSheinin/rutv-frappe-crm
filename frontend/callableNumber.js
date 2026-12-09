export function callableNumber(value) {
  const number = String(value ?? '').trim().replace(/[\s()./-]/g, '')
  if (!/^\+?[0-9]{3,15}$/.test(number)) return ''
  return /^972[0-9]{8,9}$/.test(number) ? `+${number}` : number
}
