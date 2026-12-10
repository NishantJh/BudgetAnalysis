from budget import expprofile

PAGE = """MINISTRY/DEPARTMENT Revenue Capital Total Revenue Capital Total Revenue Capital Total Revenue Capital Total
1. Central Expenditure (2+3+4) 2858708.87 886072.32 3744781.19 3065930.29 950072.24 4016002.53 3199508.04 919793.28 4119301.32 3362984.91 994444.41 4357429.32
7. Finance Commission Transfers 120858.16 ... 120858.16 132767.00 ... 132767.00 152953.00 ... 152953.00 129396.60 ... 129396.60
9. Total Expenditure through Budget (1+5) 3600914.18 1051953.22 4652867.40 3944255.27 1121089.77 5065345.04 3869086.76 1095754.98 4964841.74 4125493.52 1221821.29 5347314.81
"""


def test_stmt1():
    r = expprofile.parse_lines(PAGE.splitlines())
    assert r["central_expenditure"]["be_next"] == 4357429.32
    assert r["finance_commission_transfers"]["be"] == 132767.0 and r["finance_commission_transfers_capital"]["be"] == 0.0
    assert r["total_through_budget"]["actual"] == 4652867.40
