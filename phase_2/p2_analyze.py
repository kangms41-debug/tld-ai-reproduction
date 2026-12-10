"""Local Phase 2 TLD analysis. Python dependencies: numpy, scipy, openpyxl, matplotlib.
Run: python p2_analyze.py ORIGINAL.xlsx Q11.xlsx --out LOCAL_FOLDER
Then: node p2_workbook.mjs LOCAL_FOLDER
The Node script requires a locally installed @oai/artifact-tool package.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from openpyxl import load_workbook
from scipy import stats

LAW = "https://www.law.go.kr/LSW/admRulLsInfoR.do?admRulSeq=2100000218742&chrClsCd=010202"
EQUATION = "https://www.law.go.kr/LSW/flDownload.do?flSeq=125401461"
NAMES = ["NC1", "NC2", "NC3", "NC4"]
CS = np.array([37.1, 37.1, 52.6, 39.6])
DATASET = "확인 전 배경 후보"
COLOR = "#336B87"


def book(path, data_only=True):
    return load_workbook(path, read_only=True, data_only=data_only)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def close(a, b):
    return np.isclose(a, b, rtol=0, atol=1e-10)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    cli.add_argument("q11", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    hashes = {p: digest(p) for p in (args.original, args.q11)}
    tables = {}
    original = book(args.original)
    formula_book = book(args.original, False)
    data = list(original["DATA"].values)
    reports = list(original["판독결과"].values)
    formulas = list(formula_book["판독결과"].values)
    distribution = list(original["배부내역"].values)
    assert [x.strip() for x in data[0][15:22]] == ["Skin","Deep",*NAMES,"선종"]
    assert len(data) == 132 and len(reports) == 19 and set(r[7] for r in reports[1:]) == {"nC"}
    rows = {r[9]: (i, r) for i, r in enumerate(data[1:], 2)}
    irradiated_ids = {r[2] for r in reports[1:]}
    assert len(rows) == 131 and len(irradiated_ids) == 18 and irradiated_ids <= rows.keys()
    assert all(r[2] == d[1] and r[1] == d[0] for r, d in zip(reports[1:], distribution[10:28]))
    bg, excluded = [], []
    for key, (row, values) in rows.items():
        ncs = values[17:21]
        if key in irradiated_ids:
            assert all(isinstance(x, (int, float)) and x != 0 for x in ncs)
        elif all(isinstance(x, (int, float)) and x != 0 for x in ncs):
            bg.append((row, *ncs, str(values[21]).strip(), *values[15:17]))
        else:
            assert [i for i, x in enumerate(ncs) if x not in (None, 0)] == [2]
            excluded.append([f"DATA!J{row},R{row}:U{row}", "NC3 단일 소자"])
    assert len(bg) == 89 and len(excluded) == 24
    tables["제외24"] = [["원본 근거","분류"], *excluded]

    audit = [["조사 라벨","판독결과 E1 셀","DATA NC1 셀","E1 캐시 nC","E1 재결합 nC","차이 nC",
              "정정","원본 수식","E2–E4·Skin·Deep 일치","배부 근거"]]
    for i, report in enumerate(reports[1:], 2):
        row, source = rows[report[2]]
        formula = formulas[i-1][3]
        assert "$C$2" in formula and close(report[3], rows[reports[1][2]][1][17])
        assert np.all(close([*report[4:7], *report[8:10]], [*source[18:21], *source[15:17]]))
        old, new = report[3], source[17]
        audit.append([report[1],f"판독결과!D{i}",f"DATA!R{row}",old,new,new-old,
                      not bool(close(old,new)), "'" + formula, True, f"배부내역!A{i+9}:B{i+9}"])
    changed = sum(r[6] for r in audit[1:])
    assert changed == 17
    tables["E1 감사"] = audit

    qbook = book(args.q11)
    qrows = [r for r in qbook["질문목록"] if r[0].value == "Q11"]
    assert len(qrows) == 1
    qrow = qrows[0]
    labels = np.array([r[5] for r in bg])
    beta = labels == "BETA"
    assert sum(beta) == 2
    x = np.asarray([r[1:5] for r in bg], dtype=float)
    n = len(x)
    mu, sd = x.mean(0), x.std(0, ddof=1)
    mean_u = sd / np.sqrt(n)
    q1, med, q3 = np.quantile(x, [.25,.5,.75], axis=0)
    iqr = q3-q1
    low, high = q1-1.5*iqr, q3+1.5*iqr
    tukey = (x < low) | (x > high)
    z = (x-mu)/sd
    cov, corr = np.cov(x, rowvar=False), np.corrcoef(x, rowvar=False)
    d2 = np.einsum("ni,ij,nj->n", x-mu, np.linalg.inv(cov), x-mu)
    cutoff = stats.chi2.ppf(.99, 4)
    flags = tukey.any(1) | (np.abs(z)>3).any(1) | (d2>cutoff)
    tests = [stats.shapiro(v) for v in x.T]
    p = np.array([t.pvalue for t in tests])
    order = np.argsort(p)
    holm = np.empty(4)
    holm[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(4,0,-1)))
    ref = np.array([15.1751,15.6133,17.8502,14.8594])
    results = [["소자","n","평균 nC","SD nC","CV %","최소 nC","Q1 nC","중앙값 nC","Q3 nC","최대 nC",
                "Shapiro W","p","Holm p","Tukey 하한","Tukey 상한","Tukey 건","|z|>3 건","P1 공개 평균 차이 nC"]]
    threshold = [["소자","3s 순신호 nC","평균+3s 원신호 nC","Cs 감도 nC/mSv","3s/Cs mSv","원신호 초과 건","감도 근거"]]
    for j, name in enumerate(NAMES):
        results.append([name,n,mu[j],sd[j],100*sd[j]/mu[j],min(x[:,j]),q1[j],med[j],q3[j],max(x[:,j]),
                        tests[j].statistic,p[j],holm[j],low[j],high[j],sum(tukey[:,j]),
                        sum(np.abs(z[:,j])>3),mu[j]-ref[j]])
        threshold.append([name,3*sd[j],mu[j]+3*sd[j],CS[j],3*sd[j]/CS[j],sum(z[:,j]>3),"교수 지도메모 2.1절"])
    tables["배경 통계"] = results
    tables["3σ 참고값"] = threshold

    for name, matrix in (("Pearson r",corr),("공분산 nC²",cov),("평균 추정 공분산",cov/n)):
        tables[name] = [["소자",*NAMES], *[[label,*row] for label,row in zip(NAMES,matrix)]]
    candidates = [["근거 셀","NC1 nC","NC2 nC","NC3 nC","NC4 nC","업체 선종","Skin mSv","Deep mSv",
                   *[f"{name} z" for name in NAMES],"Mahalanobis D²","Tukey 소자","|z|>3 소자","D²>χ²(4) 99%"]]
    for i, (r,*values) in enumerate(bg):
        candidates.append([f"DATA!P{r}:V{r}",*values,*z[i],d2[i],
                           ", ".join(k for k,f in zip(NAMES,tukey[i]) if f),
                           ", ".join(k for k,f in zip(NAMES,np.abs(z[i])>3) if f),bool(d2[i]>cutoff)])
    tables["배경 후보89"] = candidates
    tables["이상치와 BETA"] = [candidates[0], *[r for i,r in enumerate(candidates[1:]) if flags[i] or beta[i]]]

    # Predict held-out background using location estimated on the other 88 badges.
    train_means = (x.sum(0)-x)/(n-1)
    train_medians = np.array([np.median(np.delete(x,i,axis=0),axis=0) for i in range(n)])
    methods = {"미보정": (np.zeros(4), x),
               "공통 평균": (np.repeat(mu.mean(),4), x-train_means.mean(1,keepdims=True)),
               "소자별 평균": (mu,x-train_means),
               "소자별 중앙값": (med,x-train_medians)}
    compare = [["방법","소자","차감 기준 nC","LOO 편향 nC","LOO MAE nC","LOO RMSE nC","LOO SD nC","LOO 음수 건",
                "조사군 보정 평균 nC","조사군 음수 건"]]
    correction = [["방법","판독 라벨","전하량 근거","NC1 순 nC","NC2 순 nC","NC3 순 nC","NC4 순 nC","Skin mSv","Deep mSv"]]
    y = np.array([rows[r[2]][1][17:21] for r in reports[1:]])
    for method, (baseline, err) in methods.items():
        corrected = y-baseline
        for j,name in enumerate(NAMES):
            v = err[:,j]
            compare.append([method,name,baseline[j],v.mean(),np.abs(v).mean(),np.sqrt(np.mean(v**2)),
                            v.std(ddof=1),sum(v<0),corrected[:,j].mean(),sum(corrected[:,j]<0)])
        for report, values in zip(reports[1:],corrected):
            row = rows[report[2]][0]
            correction.append([method,report[1],f"DATA!P{row}:U{row}",*values,*report[8:10]])
    tables["보정 비교"] = compare
    tables["조사18 보정"] = correction

    sensitivity = [["제외 기준","n","소자","평균 nC","SD nC","3s/Cs mSv","평균 변화 nC","SD 변화 nC"]]
    for rule, keep in (("없음",np.ones(n,dtype=bool)),("업체 BETA",~beta),("탐색 이상치 합집합",~flags)):
        vals = x[keep]
        for j,name in enumerate(NAMES):
            m,s = vals[:,j].mean(), vals[:,j].std(ddof=1)
            sensitivity.append([rule,len(vals),name,m,s,3*s/CS[j],m-mu[j],s-sd[j]])
    tables["민감도"] = sensitivity

    budget = [["성분","대상","표준불확도","단위","상태 및 근거"]]
    for j,name in enumerate(NAMES):
        for component,val in (("배경 배지 간 산포 s",sd[j]),("평균 추정 u(μ)",mean_u[j]),
                              ("새 배지 배경 잔차 √(s²+s²/n)",np.hypot(sd[j],mean_u[j]))):
            budget.append([component,name,val,"nC","배경 후보 89, IID 가정은 평균·새 배지 산식에만 적용"])
        budget.append(["새 배지 배경 / Cs 감도",name,np.hypot(sd[j],mean_u[j])/CS[j],"mSv","배경 항만, 감도 고정 조건"])
    w = 1/(4*CS)
    budget.append(["Cs 환산 4채널 동일 가중 결합 배경", "예시",np.sqrt(w@cov@w*(1+1/n)),"mSv","공분산 포함, 승인된 선량판독 모형 미확인"])
    budget.append(["같은 예시에서 비대각 공분산 생략","민감도",np.sqrt(w@np.diag(np.diag(cov))@w*(1+1/n)),"mSv","독립 가정 비교"])
    for rad,U in (("감마",6.0),("X선",5.9),("베타",9.4)):
        budget.append(["조사기관 기준선량 상대 u = U/2",rad,U/2,"%","교수 지도메모, k=2. 성적서 독립 대조 미완료"])
    for component in ("배지·소자 반복성 분리","판독기 장비 반복성 및 드리프트","ECC·RCF 및 감도 교정","에너지·각도 응답",
                      "페이딩·착용기간·수송/보관","판독 알고리즘 모델·교차 성분","합성 및 확대불확도"):
        budget.append([component,"Hp(10) 및 Hp(0.07)",None,None,"입력 또는 측정 모형 미확인"])
    tables["불확도 예산"] = budget

    terms = [
        ["LLD", "2 × (1.8 S₀ + F H_B) / (1 − F)",None,"제2023-1호 제4조 수식 확인, 수치 미산출",EQUATION],
        ["F", "[1.8 S / (1+B)]²",None,"동일 성능검사 범주의 B, S 필요",EQUATION],
        ["H_B", "mean(G_i), n=15",None,"발급주기 조건에서 미조사 확인된 선량계 판독선량(동일 선량량) 필요",LAW],
        ["S₀", "sample SD(G_i), n=15",None,"동일 G_i 표본의 표준편차",LAW],
        ["P_i", "(측정선량 − 기준조사선량) / 기준조사선량",None,"범주별 성능검사에서 추적 가능한 짝지은 선량 필요",LAW],
        ["B, S", "mean(P_i), sample SD(P_i)",None,"고시 성능검사 범주 및 성적서 미확인. 18개 통합 금지",LAW],
        ["Q11",str(qrow[3].value),None,str(qrow[6].value),f"질문목록!A{qrow[0].row}:H{qrow[0].row}"],
        ["조항의 신뢰수준","식의 계수 1.8을 원문 그대로 적용",None,"제4조 본문에 명시 확률수준 없음",LAW],
    ]
    tables["고시 LLD"] = [["항목","원문 산식 또는 질의","산출값","입력 확인 및 판정","근거"],*terms]

    tables = {"재검증":[["항목","결과","근거"],
         ["원자료 SHA-256",hashes[args.original],"읽기 전후 동일 확인"],
         ["Q11 엑셀 SHA-256",hashes[args.q11],"질문목록!A12:H12"],
         ["전체",len(rows),"DATA!A2:W132 (개인식별 열은 산출물 미포함)"],
         ["조사",len(irradiated_ids),"DATA!J2:J132, 판독결과!C2:C19, 배부내역!A11:B28"],
         ["배경 후보",len(bg),"조사 외, NC1–4 모두 0이 아닌 수치"],
         ["단일 소자",len(excluded),"조사 외, NC3만 0이 아닌 수치"],
         ["중복 ID",len(data)-1-len(rows),"DATA!J2:J132"],
         ["E1 변경",changed,"판독결과!D2:D19 vs DATA!J2:J132,R2:R132"],
         ["E2–E4 및 업체 선량 일치",len(audit)-1,"판독결과!E2:G19,I2:J19 vs DATA!S:U,P:Q"],
         ["업체 분류",str(dict(Counter(labels))),"DATA!V2:V132 중 배경 후보"],
         ["이상치 후보 합집합 n",int(sum(flags)),"Tukey 1.5 IQR, 절대 z>3, Mahalanobis D²>χ²₄(.99)"],
         ["P1 파일","로컬 검색에서 미발견","이전 대화에 공개된 집계·평균과 대조"],
         ["미조사 여부","개별 독립 확인 대기","89건 모두 탐색 표본으로 유지"],
         ["불확도","조건부 배경 항만 정량화","새 배지와 평균 추정치 독립, 동일 표본분포 조건"]], **tables}

    args.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert all(digest(path)==value for path,value in hashes.items())
    def native(item):
        if isinstance(item,np.generic):
            return item.item()
        raise TypeError(type(item))
    with (args.out/"p2_tables.json").open("w",encoding="utf-8") as f:
        json.dump(tables,f,ensure_ascii=False,default=native,allow_nan=False)
    plots(args.out,x,z,beta,mu,sd,tests,corr,cov,compare)
    print(json.dumps({"counts":[len(rows),len(irradiated_ids),n,len(excluded),changed],
                      "stats":results[1:],"threshold":threshold[1:],"corr":corr.tolist(),
                      "outliers":int(sum(flags)), "beta_summary":[[candidates[i+1][0],candidates[i+1][6:8],
                      candidates[i+1][-3:]] for i in np.flatnonzero(beta)],
                      "correction_rmse":[[m,float(np.sqrt(np.mean(e**2)))] for m,(_,e) in methods.items()],
                      "budget_example":[r[2] for r in budget if "가중" in r[0] or "비대각" in r[0]]},
                     ensure_ascii=False,default=native))


def plots(out,x,z,beta,mu,sd,tests,corr,cov,compare):
    fig, axes = plt.subplots(2,4,figsize=(13,6.5),layout="constrained")
    fig.suptitle("Background candidates | charge distributions and normal Q–Q (n = 89)")
    for j,name in enumerate(NAMES):
        a,b = axes[:,j]
        a.hist(x[:,j],bins="auto",color=COLOR,alpha=.8,edgecolor="white")
        a.axvline(mu[j]+3*sd[j],color="#A14A37",ls="--",label="Mean + 3s")
        a.plot(x[beta,j],np.zeros(sum(beta)),"^",color="#A14A37",label="Vendor BETA",clip_on=False)
        if j==0: a.legend(fontsize=8)
        a.set(title=name,xlabel="Charge (nC)",ylabel="Count")
        (expected,observed),(slope,intercept,_) = stats.probplot(x[:,j])
        b.scatter(expected,observed,s=11,color=COLOR)
        b.plot(expected,intercept+slope*expected,color="#A14A37",lw=1)
        b.set(title=f"W = {tests[j].statistic:.3f}  |  p = {tests[j].pvalue:.3g}",
              xlabel="Normal quantile",ylabel="Observed charge (nC)")
    fig.savefig(out/"P2_distribution_qq.png",dpi=170)
    plt.close(fig)

    fig, axes = plt.subplots(1,2,figsize=(9.5,4.2),layout="constrained")
    for ax,matrix,title,lim in zip(axes,(corr,cov),("Pearson correlation","Sample covariance (nC²)"),(1,np.abs(cov).max())):
        ax.imshow(matrix,cmap="RdBu",vmin=-lim,vmax=lim)
        for i,j in np.ndindex(matrix.shape):
            ax.text(j,i,f"{matrix[i,j]:.3f}",ha="center",va="center",
                    color="white" if abs(matrix[i,j])/lim>.65 else "#17212B")
        ax.set(xticks=range(4),yticks=range(4),xticklabels=NAMES,yticklabels=NAMES,title=title)
    fig.savefig(out/"P2_covariance.png",dpi=170)
    plt.close(fig)

    fig,axes = plt.subplots(1,2,figsize=(11,4.4),layout="constrained")
    for row in z[~beta]:
        axes[0].plot(NAMES,row,color=COLOR,alpha=.13)
    for i,row in enumerate(z[beta],1):
        axes[0].plot(NAMES,row,"o-",label=f"Vendor BETA {i}")
    for bound in (-3,3): axes[0].axhline(bound,color="#A14A37",ls="--",lw=1)
    axes[0].set(title="Vendor BETA profiles",ylabel="Standardized charge (z)")
    axes[0].legend()
    for label,i in zip(("Raw","Pooled mean","Element mean","Element median"),range(4)):
        axes[1].plot(NAMES,[r[5] for r in compare[1+4*i:5+4*i]],"o-",label=label)
    axes[1].set(title="Leave-one-out background correction",ylabel="RMSE (nC)")
    axes[1].legend()
    fig.savefig(out/"P2_beta_correction.png",dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
