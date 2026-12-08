from pathlib import Path
import importlib.util
import subprocess
import sys


def ensure_packages(packages: list[str]) -> None:
    missing = [pkg for pkg in packages if importlib.util.find_spec(pkg) is None]
    if not missing:
        return
    subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])


ensure_packages(["numpy", "pandas", "matplotlib", "seaborn", "scipy"])

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats


def show_table(data: pd.DataFrame, title: str = "") -> None:
    if title:
        print(f"\n{title}")
    try:
        from IPython.display import display
        display(data)
    except ImportError:
        print(data.to_string())


def load_retail_data(filename: str = "retail_large_dataset.csv") -> pd.DataFrame:
    search_dirs = [
        Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd(),
        Path.cwd(),
        Path("e:/DigiCrome/Python"),
    ]
    csv_path = next((d / filename for d in search_dirs if (d / filename).exists()), None)
    if csv_path is None:
        raise FileNotFoundError(f"Could not find '{filename}'.")

    df = pd.read_csv(csv_path)
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["return_flag"] = (df["return_status"] == "Yes").astype(int)
    df["revenue_per_unit"] = df["final_price"] / df["quantity"].replace(0, np.nan)
    return df


def main() -> None:
    sns.set_style("whitegrid")
    plt.rcParams["figure.figsize"] = (12, 6)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 1000)

    # 1. Load & Audit Dataset
    df = load_retail_data("retail_large_dataset.csv")
    print(f"Dataset Shape: {df.shape}")
    print(f"Duplicate Rows: {df.duplicated().sum()}")
    print("\nMissing Values:\n", df.isnull().sum())
    print("\nFirst 5 Rows:\n", df.head())

    # 2. Univariate Analysis - Numerical Variables
    num_cols = [
        "age",
        "product_price",
        "quantity",
        "discount_percentage",
        "final_price",
        "delivery_days",
    ]

    univariate_num = pd.DataFrame(
        {
            "Mean": df[num_cols].mean().round(2),
            "Median": df[num_cols].median().round(2),
            "Std Dev": df[num_cols].std().round(2),
            "Min": df[num_cols].min(),
            "Max": df[num_cols].max(),
            "Skewness": df[num_cols].skew().round(4),
            "Kurtosis": df[num_cols].kurt().round(4),
        }
    )
    show_table(univariate_num, "Univariate Numerical Summary")

    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    for ax, col in zip(axes.flat, num_cols):
        sns.histplot(df[col], bins=30, kde=True, ax=ax, color="#2b6cb0")
        ax.set_title(f"{col} (Skew={df[col].skew():.2f}, Kurt={df[col].kurt():.2f})")
        ax.set_xlabel(col)
        ax.set_ylabel("Count")
    plt.tight_layout()
    plt.savefig("univariate_numerical_distributions.png", dpi=150)
    plt.show()
    plt.close(fig)

    # 3. Univariate Analysis - Categorical Variables
    cat_cols = [
        "product_category",
        "customer_segment",
        "payment_method",
        "return_status",
        "shipping_type",
        "gender",
    ]

    for col in cat_cols:
        freq = df[col].value_counts()
        pct = (freq / len(df) * 100).round(2)
        cat_summary = pd.DataFrame({"Count": freq, "Percentage (%)": pct})
        show_table(cat_summary, f"--- {col} ---")

    # 4. Outlier Detection (IQR & Z-Score)
    outlier_summary = []
    outlier_cols = [
        "product_price",
        "quantity",
        "discount_percentage",
        "final_price",
        "delivery_days",
    ]
    upper_bounds = {}

    for col in outlier_cols:
        s = df[col].dropna()
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        upper_bounds[col] = high
        iqr_outliers = ((s < low) | (s > high)).sum()
        z_scores = np.abs(stats.zscore(s, nan_policy="omit"))
        z_outliers = (z_scores > 3).sum()
        outlier_summary.append(
            {
                "Variable": col,
                "Q1": round(q1, 2),
                "Q3": round(q3, 2),
                "IQR": round(iqr, 2),
                "Lower Bound": round(low, 2),
                "Upper Bound": round(high, 2),
                "IQR Outliers": int(iqr_outliers),
                "IQR Outlier (%)": round(iqr_outliers / len(s) * 100, 2),
                "Z>3 Outliers": int(z_outliers),
            }
        )

    outlier_df = pd.DataFrame(outlier_summary)
    show_table(outlier_df, "Outlier Detection Summary (IQR & Z-Score)")

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for ax, col in zip(axes, ["product_price", "quantity", "final_price"]):
        sns.boxplot(x=df[col], ax=ax, color="#ed8936")
        ax.set_title(f"Boxplot: {col}")
        ax.set_xlabel(col)
    plt.tight_layout()
    plt.savefig("outlier_boxplots.png", dpi=150)
    plt.show()
    plt.close(fig)

    fp_upper = upper_bounds["final_price"]
    high_value_orders = df[df["final_price"] > fp_upper][
        [
            "order_id",
            "product_category",
            "product_price",
            "quantity",
            "discount_percentage",
            "final_price",
            "customer_segment",
        ]
    ].head(10)
    show_table(
        high_value_orders,
        f"High-Value final_price Outliers (> {fp_upper:.2f}, retained as valid orders)",
    )

    # 5. Bivariate & Correlation Analysis
    corr_cols = [
        "age",
        "product_price",
        "quantity",
        "discount_percentage",
        "final_price",
        "delivery_days",
        "return_flag",
    ]
    corr_matrix = df[corr_cols].corr()

    fig_corr, ax_corr = plt.subplots(figsize=(9, 7))
    sns.heatmap(corr_matrix, annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax_corr)
    ax_corr.set_title("Pearson Correlation Matrix")
    plt.tight_layout()
    plt.savefig("pearson_correlation_matrix.png", dpi=150)
    plt.show()
    plt.close(fig_corr)

    disc_rev_corr = df["discount_percentage"].corr(df["revenue_per_unit"])
    print(f"\nCorrelation (discount_percentage vs revenue_per_unit): {round(disc_rev_corr, 4)}")

    seg_summary = df.groupby("customer_segment")["final_price"].agg(["count", "mean", "median", "sum"]).round(2)
    show_table(seg_summary, "Customer Segment vs Final Price")

    cat_summary_biv = df.groupby("product_category").agg(
        orders=("order_id", "count"),
        avg_spend=("final_price", "mean"),
        return_rate_pct=("return_flag", lambda x: x.mean() * 100),
    ).round(2)
    show_table(cat_summary_biv, "Product Category vs Spend & Return Rate")

    ship_summary_biv = df.groupby("shipping_type").agg(
        orders=("order_id", "count"),
        avg_delivery_days=("delivery_days", "mean"),
        return_rate_pct=("return_flag", lambda x: x.mean() * 100),
    ).round(2)
    show_table(ship_summary_biv, "Shipping Type vs Delivery Days & Return Rate")

    # 6. Multivariate Analysis
    df["discount_band"] = pd.cut(
        df["discount_percentage"],
        bins=[-1, 10, 20, 30],
        labels=["Low (0-10%)", "Moderate (11-20%)", "High (21-30%)"],
    )
    df["age_group"] = pd.cut(
        df["age"],
        bins=[17, 29, 45, 65],
        labels=["18-29", "30-45", "46-65"],
    )

    # 1. Product Category x Discount Band -> Average Final Price & Total Revenue
    mv_cat_disc = df.pivot_table(
        index="product_category",
        columns="discount_band",
        values="final_price",
        aggfunc="mean",
        observed=False,
    ).round(2)
    show_table(mv_cat_disc, "Multivariate 1: Avg Final Price by Category & Discount Band")

    mv_cat_disc_sum = df.pivot_table(
        index="product_category",
        columns="discount_band",
        values="final_price",
        aggfunc="sum",
        observed=False,
    ).round(2)
    show_table(mv_cat_disc_sum, "Multivariate 1b: Total Revenue by Category & Discount Band")

    # 2. Customer Segment x Age Group -> Average Spending
    mv_seg_age = df.pivot_table(
        index="customer_segment",
        columns="age_group",
        values="final_price",
        aggfunc="mean",
        observed=False,
    ).round(2)
    show_table(mv_seg_age, "Multivariate 2: Avg Final Price by Segment & Age Group")

    # 3. Shipping Type x Delivery Days -> Return Rate (%)
    mv_ship_deliv = df.pivot_table(
        index="delivery_days",
        columns="shipping_type",
        values="return_flag",
        aggfunc=lambda x: round(x.mean() * 100, 2),
    )
    show_table(mv_ship_deliv, "Multivariate 3: Return Rate (%) by Shipping Type & Delivery Days")

    # Plot Multivariate Interactions
    fig_mv, axes_mv = plt.subplots(1, 2, figsize=(15, 5.5))
    mv_cat_disc.plot(kind="bar", ax=axes_mv[0], colormap="viridis")
    axes_mv[0].set_title("Avg Final Price by Category & Discount Band")
    axes_mv[0].set_xlabel("Product Category")
    axes_mv[0].set_ylabel("Avg Final Price (INR)")
    axes_mv[0].tick_params(axis="x", rotation=30)

    mv_seg_age.plot(kind="bar", ax=axes_mv[1], colormap="magma")
    axes_mv[1].set_title("Avg Final Price by Segment & Age Group")
    axes_mv[1].set_xlabel("Customer Segment")
    axes_mv[1].set_ylabel("Avg Final Price (INR)")
    axes_mv[1].tick_params(axis="x", rotation=0)

    plt.tight_layout()
    plt.savefig("multivariate_interactions.png", dpi=150)
    plt.show()
    plt.close(fig_mv)


if __name__ == "__main__":
    main()