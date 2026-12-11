# Dataset Information

## Dataset: Real / Fake Job Posting Prediction

| Field | Value |
|---|---|
| **Kaggle URL** | https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction |
| **Original Source** | University of the Aegean — EMSCAD Project |
| **Original URL** | http://emscad.samos.aegean.gr/ |
| **Uploaded By** | Shivam Bansal (@shivamb) on Kaggle |
| **License** | CC0: Public Domain |
| **License URL** | https://creativecommons.org/publicdomain/zero/1.0/ |
| **Last Updated** | 2020-02-29 |
| **Total Rows** | ~18,000 job postings |
| **Fraudulent Rows** | ~866 (~4.8%) |
| **Legitimate Rows** | ~17,014 (~95.2%) |
| **File Name** | fake_job_postings.csv |
| **File Size** | ~16.9 MB |

## Columns Used

| Column | Type | Used for |
|---|---|---|
| title | text | TF-IDF feature |
| company_profile | text | TF-IDF feature |
| description | text | TF-IDF feature (primary) |
| requirements | text | TF-IDF feature |
| benefits | text | TF-IDF feature |
| telecommuting | binary | Structural feature |
| has_company_logo | binary | Structural feature |
| has_questions | binary | Structural feature |
| employment_type | categorical | Encoded structural feature |
| required_experience | categorical | Encoded structural feature |
| required_education | categorical | Encoded structural feature |
| **fraudulent** | **binary** | **Target label (0=real, 1=fake)** |

## Citation

If citing this dataset:

> Bansal, S. (2020). Real / Fake Job Posting Prediction [Dataset]. Kaggle.
> https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction
>
> Original: Vidros, S., Kolias, C., Kambourakis, G., & Akoglu, L. (2017).
> Automatic Detection of Online Recruitment Frauds: Characteristics, Methods, and a Public Dataset.
> Future Internet, 9(1), 6. https://doi.org/10.3390/fi9010006

## License Note

The CC0 Public Domain license means:
- ✅ Free to use for any purpose (including academic projects)
- ✅ No attribution required (though attribution is good practice)
- ✅ Can be modified and redistributed
- ✅ Suitable for coursework and portfolios
