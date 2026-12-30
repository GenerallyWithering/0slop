import { appName } from '../../../lib/app'
import { price } from '../price'

export { loadCart } from './load'
export const receipt = () => `${appName}: ${price(3)}`
export const openCart = () => import('@/features/cart/hidden_good')
