1. Scripts that I used to investigate oraccle returns the following output as per the given input provided: 

from oracle import quote
print(quote(2.0, 100, "standard"))
print(quote(2.0, 100, "electronics"))
print(quote(2.0, 100, "fragile"))
print(quote(2.0, 100, "books"))
print(quote(2.0, 100, "clothing"))
print(quote(2.0, 100, "food"))
print(quote(2.0, 100, "standard", express=True))
print(quote(2.0, 100, "standard", coupon="WELCOME10"))
print(quote(2.0, 100, "standard", express=True, coupon="WELCOME10"))
print(quote(2.0, 100, "standard", express=True, coupon="WELCOME10"))

330.0
429.0
480.0
330.0
330.0
330.0
330.0
230.0
230.0
230.0