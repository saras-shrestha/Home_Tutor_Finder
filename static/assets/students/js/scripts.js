document.addEventListener("DOMContentLoaded", function () {

    const profileInput =document.getElementById("profile_picture");

    const profilePreview =document.getElementById("profilePreview");
    const choosePhoto = document.getElementById('choosePhoto');

    const removePhoto =document.getElementById("removePhoto");
    choosePhoto.addEventListener('click', function () {
        profileInput.click();
    });
     /* Certificate */

    const certificateInput = document.getElementById("certificate");
    const certificatePreview = document.getElementById("certificatePreview");
    const chooseCertificate = document.getElementById("chooseCertificate");
    const removeCertificate = document.getElementById("removeCertificate");


    // Choose certificate
    if (chooseCertificate && certificateInput && certificatePreview && removeCertificate) {
        chooseCertificate.addEventListener("click", function () {
            certificateInput.click();
        });
    }

      /* CV */

    const cvInput = document.getElementById("cv");
    const cvPreview = document.getElementById("cvPreview");
    const chooseCV = document.getElementById("chooseCV");
    const removeCV = document.getElementById("removeCV");


    // Choose certificate
    if (chooseCV && cvInput && cvPreview && removeCV) {
        chooseCV.addEventListener("click", function () {
            cvInput.click();
        });
    }


   /* Profile picture preview */

    profileInput.addEventListener("change", function () {

        const file = this.files[0];

        if (!file) {
            return;
        }

        // Check file type

        if (!file.type.startsWith("image/")) {

            alert("Please select an image file.");

            this.value = "";

            return;
        }


        // Check file size

        if (file.size > 2 * 1024 * 1024) {

            alert("Image size must be less than 2MB.");

            this.value = "";

            return;
        }


        const reader = new FileReader();


        reader.onload = function (event) {

            profilePreview.src = event.target.result;

        };


        reader.readAsDataURL(file);

    });


    /* Remove profile picture */

    removePhoto.addEventListener("click", function () {

        profileInput.value = "";

        profilePreview.src = profilePreview.dataset.default;;

    });

    
    // Preview certificate
    certificateInput.addEventListener("change", function () {

        const file = this.files[0];

        if (!file) {
            return;
        }

        // Check file type
        if (!file.type.startsWith("image/")) {

            alert("Please select an image file.");

            this.value = "";

            return;
        }


        // Check file size
        if (file.size > 2 * 1024 * 1024) {

            alert("Image size must be less than 2MB.");

            this.value = "";

            return;
        }


        // Read image
        const reader = new FileReader();

        reader.onload = function (event) {

            certificatePreview.src = event.target.result;

        };

        reader.readAsDataURL(file);

    });


    // Remove certificate
    removeCertificate.addEventListener("click", function () {

        certificateInput.value = "";

        certificatePreview.src = certificatePreview.dataset.default;

    });
    /* certificate part ended */

  

    // Preview cv
    cvInput.addEventListener("change", function () {

        const file = this.files[0];

        if (!file) {
            return;
        }

        // Check file type
        if (!file.type.startsWith("image/")) {

            alert("Please select an image file.");

            this.value = "";

            return;
        }


        // Check file size
        if (file.size > 2 * 1024 * 1024) {

            alert("Image size must be less than 2MB.");

            this.value = "";

            return;
        }


        // Read image
        const reader = new FileReader();

        reader.onload = function (event) {

            cvPreview.src = event.target.result;

        };

        reader.readAsDataURL(file);

    });


    // Remove certificate
    removeCV.addEventListener("click", function () {

        cvInput.value = "";

        cvPreview.src = cvPreview.dataset.default;;

    });
    /* cv part ended */

    /* Form validation */

    const form =
        document.getElementById("profileForm");


    form.addEventListener("submit", function (event) {

        const fullName =
            document.getElementById("full_name").value.trim();

        const phone =
            document.getElementById("phone").value.trim();


        if (fullName === "") {

            alert("Please enter your full name.");

            event.preventDefault();

            return;
        }

        // if (phone !== "" &&
        //     !/^[0-9]{10}$/.test(phone)) {

        //     alert(
        //         "Please enter a valid 10-digit phone number."
        //     );

        //     event.preventDefault();

        //     return;
        // }

    });


});