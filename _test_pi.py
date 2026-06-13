import math, time

# Chudnovsky algorithm for pi calculation
def pi_chudnovsky(digits):
    from decimal import Decimal, getcontext
    getcontext().prec = digits + 10
    
    C = 426880 * Decimal(10005).sqrt()
    K = Decimal(6)
    M = Decimal(1)
    X = Decimal(1)
    L = Decimal(13591409)
    S = Decimal(13591409)
    
    for i in range(1, digits):
        M = M * (K**3 - 16*K) / (i**3)
        K += 12
        L += 545140134
        X *= -262537412640768000
        S += M * L / X
    
    return str(C / S)[:digits+1]

start = time.time()
pi = pi_chudnovsky(100)
elapsed = time.time() - start
print(f"圆周率 100 位: {pi}")
print(f"计算耗时: {elapsed:.4f}s")
pi_ok = pi[:12] == '3.1415926535'
print(f"验证 3.1415926535: {'OK 匹配' if pi_ok else 'FAIL 不匹配'}")
print("沙箱状态: 裸 exec，无拘束（也是风险点）")
